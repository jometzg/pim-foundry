"""
Tests for PIM activation detection.
"""

import pytest
from datetime import datetime, timedelta
from unittest.mock import Mock, patch

from scanner.pim_detector import PIMDetector, PIMActivation
from tests.conftest import create_mock_query_response


class TestPIMDetector:
    """Test PIM activation detection."""
    
    @pytest.fixture
    def mock_executor(self):
        """Mock query executor."""
        return Mock()
    
    @pytest.fixture
    def detector(self, mock_executor):
        """Create PIM detector with mock executor."""
        return PIMDetector(mock_executor)
    
    def test_scan_activations_success(self, detector, mock_executor, sample_pim_query_results):
        """Test successful PIM activation scan."""
        # Now uses execute_generated_query instead of execute_query
        mock_executor.execute_generated_query.return_value = sample_pim_query_results
        
        activations = detector.scan_activations(lookback_hours=24)
        
        assert len(activations) == 2
        assert activations[0].user_principal == "john.doe@contoso.com"
        assert activations[1].user_principal == "jane.smith@contoso.com"
        assert activations[0].is_self_authorized == True
        assert activations[1].is_self_authorized == False
        
        # Verify AI-generated query was used
        mock_executor.execute_generated_query.assert_called_once()
        call_args = mock_executor.execute_generated_query.call_args
        assert "PIM" in call_args.kwargs['task_description']
        assert "AuditLogs" in call_args.kwargs['task_description']
    
    def test_scan_activations_empty_results(self, detector, mock_executor):
        """Test scan with no activations."""
        mock_executor.execute_generated_query.return_value = []
        
        activations = detector.scan_activations()
        
        assert len(activations) == 0
    
    def test_scan_activations_with_expiration(self, detector, mock_executor):
        """Test activation with expiration event."""
        base_time = datetime.utcnow() - timedelta(hours=2)
        expiration_time = base_time + timedelta(hours=4)
        
        results = [
            {
                "TimeGenerated": base_time,
                "OperationName": "Add member to role completed (PIM activation)",
                "CorrelationId": "test-correlation-id",
                "InitiatedByUser": "test@contoso.com",
                "TargetUser": "test@contoso.com",
                "TargetDisplayName": "Test User",
                "IsSelfAuthorized": True,
                "RequestReason": "Testing",
                "Result": "success"
            },
            {
                "TimeGenerated": expiration_time,
                "OperationName": "Role expiration (PIM activation)",
                "CorrelationId": "test-correlation-id",
                "InitiatedByUser": "test@contoso.com",
                "TargetUser": "test@contoso.com",
                "TargetDisplayName": "Test User",
                "IsSelfAuthorized": True,
                "RequestReason": "",
                "Result": "success"
            }
        ]
        
        mock_executor.execute_generated_query.return_value = results
        
        activations = detector.scan_activations()
        
        assert len(activations) == 1
        assert activations[0].expiration_time == expiration_time
    
    def test_scan_activations_default_expiration(self, detector, mock_executor):
        """Test activation without expiration uses 8-hour default."""
        base_time = datetime.utcnow() - timedelta(hours=2)
        
        results = [
            {
                "TimeGenerated": base_time,
                "OperationName": "Add member to role completed (PIM activation)",
                "CorrelationId": "test-correlation-id",
                "InitiatedByUser": "test@contoso.com",
                "TargetUser": "test@contoso.com",
                "TargetDisplayName": "Test User",
                "IsSelfAuthorized": True,
                "RequestReason": "Testing",
                "Result": "success"
            }
        ]
        
        mock_executor.execute_generated_query.return_value = results
        
        activations = detector.scan_activations()
        
        assert len(activations) == 1
        expected_expiration = base_time + timedelta(hours=8)
        assert activations[0].expiration_time == expected_expiration
    
    def test_scan_activations_invalid_row(self, detector, mock_executor):
        """Test scan handles invalid rows gracefully."""
        results = [
            {
                "TimeGenerated": datetime.utcnow(),
                "OperationName": "Add member to role completed (PIM activation)",
                "CorrelationId": "valid-id",
                # Missing InitiatedByUser (the actual required field - user email)
                # InitiatedByUser is extracted from InitiatedBy.user.userPrincipalName
                "TargetDisplayName": "Contributor",  # This is the role, not the user
                "IsSelfAuthorized": True,
                "RequestReason": "Testing",
                "Result": "success"
            }
        ]
        
        mock_executor.execute_generated_query.return_value = results
        
        # Should not crash, just skip invalid rows (missing user email)
        activations = detector.scan_activations()
        
        assert len(activations) == 0


class TestPIMActivation:
    """Test PIMActivation dataclass."""
    
    def test_duration_hours(self, sample_pim_activation):
        """Test duration calculation."""
        duration = sample_pim_activation.duration_hours()
        
        assert duration == 8.0
