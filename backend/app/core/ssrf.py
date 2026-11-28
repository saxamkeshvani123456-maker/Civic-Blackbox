import ipaddress
import urllib.parse
from typing import Optional
import idna

class SSRFSecurityViolation(ValueError):
    """
    Explicitly signals a deliberate security policy violation for SSRF protection.
    This exception is distinct from generic parsing errors and must never be masked.
    """
    pass

class SSRFValidator:
    """
    Validates user-supplied URLs and target domains against SSRF risks.
    Enforces scheme, credential stripping, IP policy, IDNA punycode normalization,
    and port boundaries.
    """
    ALLOWED_SCHEMES = {"http", "https"}
    BLOCKED_HOSTNAMES = {
        "localhost",
        "localhost.localdomain",
        "broadcasthost",
        "0.0.0.0",
        "127.0.0.1",
        "::1"
    }

    @classmethod
    def validate_and_normalize(cls, raw_url: str) -> str:
        """
        Validates target URL and returns a sanitized, normalized representation.
        Raises SSRFSecurityViolation if security policy is violated.
        """
        raw_url = raw_url.strip()
        if not raw_url:
            raise SSRFSecurityViolation("Target URL cannot be empty")

        # Normalize URL with scheme if omitted (e.g. 'example.com' -> 'http://example.com')
        parse_target = raw_url if "://" in raw_url else f"http://{raw_url}"
        parsed = urllib.parse.urlsplit(parse_target)

        # 1. Scheme check: only HTTP and HTTPS
        scheme = parsed.scheme.lower()
        if scheme not in cls.ALLOWED_SCHEMES:
            raise SSRFSecurityViolation(f"Unsupported protocol scheme '{scheme}'. Only HTTP and HTTPS are permitted.")

        # 2. Reject credentials (user:pass@host)
        if parsed.username is not None or parsed.password is not None:
            raise SSRFSecurityViolation("Credential-bearing URLs (user:pass@host) are strictly prohibited")

        # 3. Hostname extraction & validation
        hostname = parsed.hostname
        if not hostname:
            raise SSRFSecurityViolation("Target URL is missing a valid hostname")

        # Normalize trailing DNS dot (e.g. 'example.com.' -> 'example.com')
        if hostname.endswith("."):
            hostname = hostname.rstrip(".")

        hostname_clean = hostname.strip("[]").lower()

        # 4. Port validation if specified
        port = None
        try:
            port = parsed.port
            if port is not None and not (1 <= port <= 65535):
                raise SSRFSecurityViolation(f"Invalid port number: {port}. Port must be between 1 and 65535.")
        except ValueError as pe:
            # Non-numeric port in URL
            raise SSRFSecurityViolation(f"Malformed URL port: {pe}")

        # 5. Distinguish IP literals from domain names
        is_ip, normalized_host = cls._process_host(hostname_clean)

        # Re-construct authority for normalized URL
        if is_ip and ":" in normalized_host:
            # Bracket IPv6 address
            netloc_host = f"[{normalized_host}]"
        else:
            netloc_host = normalized_host

        if port is not None:
            netloc = f"{netloc_host}:{port}"
        else:
            netloc = netloc_host

        # Preserve path, query, fragment
        path = parsed.path if parsed.path else "/"
        normalized_url = urllib.parse.urlunsplit((scheme, netloc, path, parsed.query, parsed.fragment))
        return normalized_url

    @classmethod
    def _process_host(cls, host_clean: str) -> tuple[bool, str]:
        """
        Determines whether host is an IP literal or domain name.
        Enforces policy separately.
        Returns: (is_ip: bool, normalized_host: str)
        """
        # Step A: Attempt IP literal parsing
        ip_obj = None
        try:
            ip_obj = ipaddress.ip_address(host_clean)
        except ValueError:
            # Not an IP literal, proceed to domain processing
            ip_obj = None

        if ip_obj is not None:
            # Host IS an IP literal. Enforce IP security policy.
            cls._enforce_ip_policy(ip_obj, host_clean)
            return True, str(ip_obj)

        # Step B: Host is a domain name. Enforce domain security policy.
        # Check blocked localhost literal names
        if host_clean in cls.BLOCKED_HOSTNAMES or host_clean.endswith(".localhost"):
            raise SSRFSecurityViolation(f"Prohibited local loopback hostname: {host_clean}")

        # Normalize Internationalized Domain Names (IDN) to ASCII Punycode
        try:
            punycode_host = idna.encode(host_clean, uts46=True).decode("ascii")
        except Exception as e:
            raise SSRFSecurityViolation(f"Invalid domain name or IDNA encoding error: {e}")

        # Re-check punycode output against blocked hostnames
        if punycode_host in cls.BLOCKED_HOSTNAMES or punycode_host.endswith(".localhost"):
            raise SSRFSecurityViolation(f"Prohibited local loopback hostname: {punycode_host}")

        return False, punycode_host

    @classmethod
    def _enforce_ip_policy(cls, ip_obj: ipaddress.IPv4Address | ipaddress.IPv6Address, raw_str: str) -> None:
        """
        Enforces strict network security policy on IP literals.
        Rejects loopback, private, link-local, reserved, multicast, unspecified, and cloud metadata.
        Handles IPv4-mapped IPv6 addresses.
        """
        # Handle IPv4-mapped IPv6 (e.g. ::ffff:127.0.0.1)
        if isinstance(ip_obj, ipaddress.IPv6Address) and ip_obj.ipv4_mapped:
            mapped_ipv4 = ip_obj.ipv4_mapped
            cls._enforce_ip_policy(mapped_ipv4, f"mapped {mapped_ipv4}")

        if ip_obj.is_loopback:
            raise SSRFSecurityViolation(f"Prohibited loopback IP address: {raw_str}")
        if ip_obj.is_private:
            raise SSRFSecurityViolation(f"Prohibited private network IP address: {raw_str}")
        if ip_obj.is_link_local:
            raise SSRFSecurityViolation(f"Prohibited link-local IP address: {raw_str}")
        if ip_obj.is_reserved:
            raise SSRFSecurityViolation(f"Prohibited reserved IP address: {raw_str}")
        if ip_obj.is_multicast:
            raise SSRFSecurityViolation(f"Prohibited multicast IP address: {raw_str}")
        if ip_obj.is_unspecified:
            raise SSRFSecurityViolation(f"Prohibited unspecified IP address: {raw_str}")

        # Cloud metadata address explicit block
        if str(ip_obj) == "169.254.169.254":
            raise SSRFSecurityViolation("Prohibited cloud instance metadata service IP: 169.254.169.254")
