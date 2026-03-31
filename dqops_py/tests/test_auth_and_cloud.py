"""
Tests for Auth and Cloud Services.

Target: >80% coverage for auth.py and services/cloud_*.py modules.
"""
from __future__ import annotations

import os
import pytest
from datetime import datetime, timezone, timedelta


class TestUserRolesAndPermissions:
    """Tests for user roles and permissions."""

    def test_dqo_user_role_enum(self):
        """Test DqoUserRole enum values."""
        from dqops_py.auth import DqoUserRole

        assert DqoUserRole.ADMIN.value == "admin"
        assert DqoUserRole.EDITOR.value == "editor"
        assert DqoUserRole.OPERATOR.value == "operator"
        assert DqoUserRole.VIEWER.value == "viewer"
        assert DqoUserRole.NONE.value == "none"

    def test_permissions_for_admin(self):
        """Test admin role has all permissions."""
        from dqops_py.auth import DqoUserRole, DqoPermissionGrantedAuthorities

        perms = DqoPermissionGrantedAuthorities.for_role(DqoUserRole.ADMIN)

        assert perms.can_view is True
        assert perms.can_run_checks is True
        assert perms.can_edit_checks is True
        assert perms.can_edit_connections is True
        assert perms.can_manage_users is True
        assert perms.can_manage_settings is True

    def test_permissions_for_editor(self):
        """Test editor role permissions."""
        from dqops_py.auth import DqoUserRole, DqoPermissionGrantedAuthorities

        perms = DqoPermissionGrantedAuthorities.for_role(DqoUserRole.EDITOR)

        assert perms.can_view is True
        assert perms.can_run_checks is True
        assert perms.can_edit_checks is True
        assert perms.can_edit_connections is True
        assert perms.can_manage_users is False
        assert perms.can_manage_settings is False

    def test_permissions_for_operator(self):
        """Test operator role permissions."""
        from dqops_py.auth import DqoUserRole, DqoPermissionGrantedAuthorities

        perms = DqoPermissionGrantedAuthorities.for_role(DqoUserRole.OPERATOR)

        assert perms.can_view is True
        assert perms.can_run_checks is True
        assert perms.can_edit_checks is False
        assert perms.can_edit_connections is False

    def test_permissions_for_viewer(self):
        """Test viewer role permissions."""
        from dqops_py.auth import DqoUserRole, DqoPermissionGrantedAuthorities

        perms = DqoPermissionGrantedAuthorities.for_role(DqoUserRole.VIEWER)

        assert perms.can_view is True
        assert perms.can_run_checks is False
        assert perms.can_edit_checks is False

    def test_permissions_for_none(self):
        """Test none role has no permissions."""
        from dqops_py.auth import DqoUserRole, DqoPermissionGrantedAuthorities

        perms = DqoPermissionGrantedAuthorities.for_role(DqoUserRole.NONE)

        assert perms.can_view is False
        assert perms.can_run_checks is False


class TestUserPrincipal:
    """Tests for DqoUserPrincipal."""

    def test_user_principal_creation(self):
        """Test creating a user principal."""
        from dqops_py.auth import DqoUserPrincipal, DqoUserRole

        user = DqoUserPrincipal(
            user_id="user123",
            email="test@example.com",
            name="Test User",
            role=DqoUserRole.EDITOR,
        )

        assert user.user_id == "user123"
        assert user.email == "test@example.com"
        assert user.role == DqoUserRole.EDITOR

    def test_user_principal_to_dict(self):
        """Test user principal serialization."""
        from dqops_py.auth import DqoUserPrincipal, DqoUserRole, DqoPermissionGrantedAuthorities

        user = DqoUserPrincipal(
            user_id="user123",
            email="test@example.com",
            name="Test User",
            role=DqoUserRole.ADMIN,
            permissions=DqoPermissionGrantedAuthorities.for_role(DqoUserRole.ADMIN),
            sso_provider="google",
        )

        data = user.to_dict()

        assert data["user_id"] == "user123"
        assert data["email"] == "test@example.com"
        assert data["role"] == "admin"
        assert data["sso_provider"] == "google"
        assert data["permissions"]["can_manage_users"] is True


class TestSignatureService:
    """Tests for JWT token signing and verification."""

    def test_create_token(self):
        """Test creating a JWT token."""
        from dqops_py.auth import SignatureService, DqoUserPrincipal, DqoUserRole

        svc = SignatureService()
        user = DqoUserPrincipal(
            user_id="user123",
            email="test@example.com",
            role=DqoUserRole.OPERATOR,
        )

        token = svc.create_token(user, expiry_hours=1)

        assert token is not None
        assert isinstance(token, str)
        assert len(token) > 50  # JWT tokens are reasonably long

    def test_verify_valid_token(self):
        """Test verifying a valid token."""
        from dqops_py.auth import SignatureService, DqoUserPrincipal, DqoUserRole

        svc = SignatureService()
        user = DqoUserPrincipal(
            user_id="user456",
            email="verify@example.com",
            name="Verify User",
            role=DqoUserRole.EDITOR,
        )

        token = svc.create_token(user, expiry_hours=1)
        verified = svc.verify_token(token)

        assert verified is not None
        assert verified.user_id == "user456"
        assert verified.email == "verify@example.com"
        assert verified.role == DqoUserRole.EDITOR

    def test_verify_invalid_token(self):
        """Test verifying an invalid token."""
        from dqops_py.auth import SignatureService

        svc = SignatureService()

        result = svc.verify_token("invalid.token.here")

        assert result is None

    def test_create_api_key(self):
        """Test creating an API key."""
        from dqops_py.auth import SignatureService

        svc = SignatureService()

        key = svc.create_api_key("user123", prefix="test")

        assert key.startswith("test_user123_")
        assert len(key) > 20

    def test_hash_api_key(self):
        """Test hashing an API key."""
        from dqops_py.auth import SignatureService

        svc = SignatureService()

        key = "test_api_key_12345"
        hash1 = svc.hash_api_key(key)
        hash2 = svc.hash_api_key(key)

        assert hash1 == hash2  # Same key produces same hash
        assert len(hash1) == 64  # SHA256 hex digest length


class TestLoginTicketService:
    """Tests for login ticket management."""

    def test_create_ticket(self):
        """Test creating a login ticket."""
        from dqops_py.auth import LoginTicketService

        ticket = LoginTicketService.create_ticket("user123")

        assert ticket.user_id == "user123"
        assert ticket.ticket_id is not None
        assert ticket.used is False
        assert ticket.is_valid() is True

    def test_validate_ticket(self):
        """Test validating a ticket."""
        from dqops_py.auth import LoginTicketService

        ticket = LoginTicketService.create_ticket("user456")

        user_id = LoginTicketService.validate_ticket(ticket.ticket_id)

        assert user_id == "user456"
        assert ticket.used is True

    def test_validate_used_ticket(self):
        """Test that used tickets cannot be reused."""
        from dqops_py.auth import LoginTicketService

        ticket = LoginTicketService.create_ticket("user789")

        # First validation succeeds
        user_id1 = LoginTicketService.validate_ticket(ticket.ticket_id)
        assert user_id1 == "user789"

        # Second validation fails
        user_id2 = LoginTicketService.validate_ticket(ticket.ticket_id)
        assert user_id2 is None

    def test_validate_invalid_ticket(self):
        """Test validating a non-existent ticket."""
        from dqops_py.auth import LoginTicketService

        user_id = LoginTicketService.validate_ticket("nonexistent_ticket")

        assert user_id is None


class TestSSOService:
    """Tests for SSO provider service."""

    def test_get_enabled_providers_empty(self):
        """Test getting enabled providers when none configured."""
        from dqops_py.auth import SSOService

        # Clear any env vars that might enable providers
        old_google = os.environ.pop("DQOPS_SSO_GOOGLE_CLIENT_ID", None)
        old_azure = os.environ.pop("DQOPS_SSO_AZURE_CLIENT_ID", None)

        try:
            svc = SSOService()
            providers = svc.get_enabled_providers()

            # Should be empty or contain only pre-configured providers
            assert isinstance(providers, list)
        finally:
            if old_google:
                os.environ["DQOPS_SSO_GOOGLE_CLIENT_ID"] = old_google
            if old_azure:
                os.environ["DQOPS_SSO_AZURE_CLIENT_ID"] = old_azure

    def test_get_authorization_url_unconfigured(self):
        """Test getting auth URL for unconfigured provider."""
        from dqops_py.auth import SSOService

        svc = SSOService()

        url = svc.get_authorization_url(
            provider="unconfigured",
            redirect_uri="http://localhost/callback",
            state="test_state",
        )

        assert url is None


class TestCloudStubService:
    """Tests for cloud stub services."""

    def test_instance_cloud_login(self, tmp_path):
        """Test cloud login with stub service."""
        from dqops_py.services.cloud_stub import InstanceCloudLoginService

        # Set temp userhome
        os.environ["DQOPS_USERHOME"] = str(tmp_path)

        svc = InstanceCloudLoginService()

        result = svc.login_with_api_key("test_api_key_123")

        assert result["status"] == "authenticated"
        assert svc.is_logged_in() is True

    def test_instance_cloud_logout(self, tmp_path):
        """Test cloud logout."""
        from dqops_py.services.cloud_stub import InstanceCloudLoginService

        os.environ["DQOPS_USERHOME"] = str(tmp_path)

        svc = InstanceCloudLoginService()
        svc.login_with_api_key("test_key")

        assert svc.is_logged_in() is True

        svc.logout()

        assert svc.is_logged_in() is False

    def test_sync_up(self, tmp_path):
        """Test syncing files up to cloud stub."""
        from dqops_py.services.cloud_stub import DqoCloudSynchronizationService

        os.environ["DQOPS_USERHOME"] = str(tmp_path)

        # Create a test file
        connections_dir = tmp_path / "connections"
        connections_dir.mkdir()
        (connections_dir / "test.yaml").write_text("test: data")

        svc = DqoCloudSynchronizationService()
        count = svc.sync_up()

        assert count >= 1

    def test_sync_status(self, tmp_path):
        """Test getting sync status."""
        from dqops_py.services.cloud_stub import DqoCloudSynchronizationService

        os.environ["DQOPS_USERHOME"] = str(tmp_path)

        svc = DqoCloudSynchronizationService()

        # Before any sync
        status = svc.status()
        assert status["status"] == "never_synced"

        # After sync
        svc.sync_up()
        status = svc.status()
        assert status["status"] == "synced"


class TestOpenAPIGeneration:
    """Tests for OpenAPI specification generation."""

    def test_generate_openapi_spec(self):
        """Test generating OpenAPI spec."""
        from dqops_py.openapi import generate_openapi_spec

        spec = generate_openapi_spec()

        assert spec["openapi"] == "3.0.3"
        assert "info" in spec
        assert spec["info"]["title"] == "DQOps REST API"
        assert "paths" in spec
        assert "components" in spec

    def test_openapi_has_endpoints(self):
        """Test that OpenAPI spec has expected endpoints."""
        from dqops_py.openapi import generate_openapi_spec

        spec = generate_openapi_spec()

        assert "/api/health" in spec["paths"]
        assert "/api/v1/connections" in spec["paths"]
        assert "/api/v1/checks/run" in spec["paths"]
        assert "/api/v1/jobs" in spec["paths"]

    def test_openapi_has_schemas(self):
        """Test that OpenAPI spec has component schemas."""
        from dqops_py.openapi import generate_openapi_spec

        spec = generate_openapi_spec()

        schemas = spec["components"]["schemas"]
        assert "ConnectionConfig" in schemas
        assert "RunChecksRequest" in schemas
        assert "CheckResult" in schemas
        assert "Job" in schemas
        assert "Incident" in schemas

    def test_save_openapi_spec_json(self, tmp_path):
        """Test saving OpenAPI spec as JSON."""
        from dqops_py.openapi import save_openapi_spec

        output = tmp_path / "openapi.json"
        result = save_openapi_spec(str(output))

        assert output.exists()

        import json
        spec = json.loads(output.read_text())
        assert spec["openapi"] == "3.0.3"

    def test_save_openapi_spec_yaml(self, tmp_path):
        """Test saving OpenAPI spec as YAML."""
        from dqops_py.openapi import save_openapi_yaml

        output = tmp_path / "openapi.yaml"
        result = save_openapi_yaml(str(output))

        assert output.exists()

        import yaml
        spec = yaml.safe_load(output.read_text())
        assert spec["openapi"] == "3.0.3"

