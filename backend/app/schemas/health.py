from pydantic import BaseModel, Field
from typing import Dict, Any
from datetime import datetime

class HealthComponentStatus(BaseModel):
    connected: bool
    status: str
    details: Dict[str, Any] = Field(default_factory=dict)

class HealthResponse(BaseModel):
    status: str = Field(description="'healthy' if core services are connected, 'degraded' otherwise")
    app_name: str
    version: str
    environment: str
    timestamp_utc: datetime
    components: Dict[str, HealthComponentStatus]
