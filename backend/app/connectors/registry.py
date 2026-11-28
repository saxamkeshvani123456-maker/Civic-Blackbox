import logging
from typing import Dict, Type, List, Optional
from app.connectors.base import BaseConnector
from app.schemas.incident import IncidentCategory

logger = logging.getLogger(__name__)

class ConnectorRegistry:
    """
    Central registry for external data connectors.
    Enforces modular registration and category-to-connector mapping.
    """
    _connectors: Dict[str, Type[BaseConnector]] = {}
    _category_map: Dict[IncidentCategory, List[str]] = {cat: [] for cat in IncidentCategory}

    @classmethod
    def register(
        cls,
        provider_id: str,
        connector_cls: Type[BaseConnector],
        supported_categories: Optional[List[IncidentCategory]] = None
    ):
        """
        Register a verified data connector class.
        """
        cls._connectors[provider_id] = connector_cls
        logger.info("Registered connector [%s] -> %s", provider_id, connector_cls.__name__)
        
        if supported_categories:
            for cat in supported_categories:
                if provider_id not in cls._category_map[cat]:
                    cls._category_map[cat].append(provider_id)

    @classmethod
    def get(cls, provider_id: str) -> Optional[Type[BaseConnector]]:
        """Retrieve connector class by unique provider ID."""
        return cls._connectors.get(provider_id)

    @classmethod
    def get_for_category(cls, category: IncidentCategory) -> List[Type[BaseConnector]]:
        """Retrieve all registered connector classes for a specific civic incident category."""
        provider_ids = cls._category_map.get(category, [])
        return [cls._connectors[pid] for pid in provider_ids if pid in cls._connectors]

    @classmethod
    def list_registered(cls) -> Dict[str, Dict[str, Any]]:
        """List all active registered connectors and metadata."""
        return {
            pid: {
                "class": cls_ref.__name__,
                "provider_id": cls_ref.provider_id,
                "timeout_seconds": cls_ref.default_timeout_seconds,
                "cache_ttl_seconds": cls_ref.cache_ttl_seconds
            }
            for pid, cls_ref in cls._connectors.items()
        }
