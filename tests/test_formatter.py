"""
Tests for report formatting.
"""

import pytest
from datetime import datetime, timedelta

from report.formatter import ReportFormatter
from scanner.pim_detector import PIMActivation
from correlator.activity_tracker import UserActivity


class TestReportFormatter:
    """Test report generation."""
    
    @pytest.fixture
    def formatter(self):
        """Create report formatter."""
        return ReportFormatter()
    
    def test_generate_pim_report_with_activities(
        self,
        formatter,
        sample_pim_activation,
        sample_user_activities
    ):
        """Test complete PIM report generation."""
        activations = [sample_pim_activation]
        activities_map = {
            sample_pim_activation.user_principal: sample_user_activities
        }
        
        report = formatter.generate_pim_report(activations, activities_map)
        
        assert "# PIM Activity Report" in report
        assert "**Generated**" in report
        assert sample_pim_activation.user_principal in report
        assert "Emergency production fix" in report
        assert str(len(sample_user_activities)) in report
    
    def test_generate_pim_report_no_activities(
        self,
        formatter,
        sample_pim_activation
    ):
        """Test report with no activities."""
        activations = [sample_pim_activation]
        activities_map = {sample_pim_activation.user_principal: []}
        
        report = formatter.generate_pim_report(activations, activities_map)
        
        assert "No activities detected" in report
    
    def test_generate_pim_report_empty(self, formatter):
        """Test report with no activations."""
        report = formatter.generate_pim_report([], {})
        
        assert "No PIM activations found" in report
    
    def test_format_activation_summary(
        self,
        formatter,
        sample_pim_activation
    ):
        """Test activation summary formatting."""
        activations = [sample_pim_activation]
        
        summary = formatter.format_activation_summary(activations)
        
        assert "Found 1 elevated user(s)" in summary
        assert sample_pim_activation.user_principal in summary
        assert "activated" in summary
    
    def test_format_activation_summary_empty(self, formatter):
        """Test summary with no activations."""
        summary = formatter.format_activation_summary([])
        
        assert "No PIM activations found" in summary
    
    def test_format_activities(
        self,
        formatter,
        sample_user_activities
    ):
        """Test activity formatting."""
        user = "test@contoso.com"
        
        output = formatter.format_activities(user, sample_user_activities)
        
        assert user in output
        assert str(len(sample_user_activities)) in output
        assert "Success" in output
    
    def test_format_activities_empty(self, formatter):
        """Test formatting with no activities."""
        output = formatter.format_activities("test@contoso.com", [])
        
        assert "No activities found" in output
    
    def test_format_table(self, formatter):
        """Test table formatting."""
        headers = ["Column1", "Column2", "Column3"]
        rows = [
            ["Value1", "Value2", "Value3"],
            ["Value4", "Value5", "Value6"]
        ]
        
        table = formatter.format_table(headers, rows)
        
        assert "Column1" in table
        assert "Column2" in table
        assert "Value1" in table
        assert "Value4" in table
        assert "|" in table
        assert "-" in table
    
    def test_format_table_empty(self, formatter):
        """Test table with no rows."""
        headers = ["Column1", "Column2"]
        
        table = formatter.format_table(headers, [])
        
        assert "No data to display" in table
