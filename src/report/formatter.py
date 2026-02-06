"""
Report generation and formatting.

Generates markdown-formatted reports of PIM activities and user actions.
"""

import logging
from datetime import datetime
from typing import List, Dict
from io import StringIO

from scanner.pim_detector import PIMActivation
from correlator.activity_tracker import UserActivity


logger = logging.getLogger(__name__)


class ReportFormatter:
    """Formats PIM activity data into readable markdown reports."""
    
    def generate_pim_report(
        self,
        activations: List[PIMActivation],
        activities_map: Dict[str, List[UserActivity]]
    ) -> str:
        """
        Generate complete PIM activity report.
        
        Args:
            activations: List of PIM activations
            activities_map: Map of user principal to their activities
            
        Returns:
            Markdown-formatted report string
        """
        logger.info(f"Generating report for {len(activations)} activation(s)")
        
        output = StringIO()
        
        # Header
        output.write("# PIM Activity Report\n\n")
        output.write(f"**Generated**: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')} UTC\n\n")
        
        if not activations:
            output.write("No PIM activations found in the specified time period.\n")
            return output.getvalue()
        
        # Summary
        output.write(f"**Total Elevated Users**: {len(activations)}\n\n")
        output.write("---\n\n")
        
        # Individual user sections
        output.write("## Elevated Users\n\n")
        
        for i, activation in enumerate(activations, 1):
            output.write(self._format_activation(i, activation, activities_map.get(activation.user_principal, [])))
            output.write("\n")
        
        return output.getvalue()
    
    def _format_activation(
        self,
        index: int,
        activation: PIMActivation,
        activities: List[UserActivity]
    ) -> str:
        """
        Format a single activation with its activities.
        
        Args:
            index: Activation number in report
            activation: PIMActivation object
            activities: List of activities during elevation
            
        Returns:
            Formatted markdown string
        """
        output = StringIO()
        
        # User header
        output.write(f"### {index}. {activation.user_principal}\n\n")
        
        # Activation details
        output.write(f"- **Requestor**: {activation.requestor}\n")
        output.write(f"- **Activation Time**: {activation.activation_time.strftime('%Y-%m-%d %H:%M:%S')} UTC\n")
        output.write(f"- **Expiration Time**: {activation.expiration_time.strftime('%Y-%m-%d %H:%M:%S')} UTC\n")
        output.write(f"- **Duration**: {activation.duration_hours():.1f} hours\n")
        output.write(f"- **Self-Authorized**: {'Yes' if activation.is_self_authorized else 'No'}\n")
        output.write(f"- **Reason**: {activation.reason}\n\n")
        
        # Activities section
        output.write("#### Activities During Elevation\n\n")
        
        if not activities:
            output.write("*No activities detected*\n\n")
        else:
            output.write(f"*Total: {len(activities)} activit{'y' if len(activities) == 1 else 'ies'}*\n\n")
            for activity in activities:
                output.write(f"- {activity}\n")
            output.write("\n")
        
        output.write("---\n\n")
        
        return output.getvalue()
    
    def format_activation_summary(
        self,
        activations: List[PIMActivation]
    ) -> str:
        """
        Format a brief summary of activations.
        
        Args:
            activations: List of PIM activations
            
        Returns:
            Formatted summary string
        """
        if not activations:
            return "No PIM activations found."
        
        output = StringIO()
        output.write(f"📊 Found {len(activations)} elevated user(s):\n\n")
        
        for i, activation in enumerate(activations, 1):
            hours_ago = (datetime.utcnow() - activation.activation_time).total_seconds() / 3600
            output.write(
                f"{i}. **{activation.user_principal}** "
                f"(activated {hours_ago:.1f}h ago)\n"
            )
        
        return output.getvalue()
    
    def format_activities(
        self,
        user_principal: str,
        activities: List[UserActivity]
    ) -> str:
        """
        Format activities for a specific user in a clean, service-focused format.
        
        Args:
            user_principal: User's UPN
            activities: List of activities
            
        Returns:
            Formatted activities string
        """
        if not activities:
            return f"No activities found for {user_principal}."
        
        output = StringIO()
        output.write(f"📋 **Activities for {user_principal}**\n\n")
        output.write(f"*Total: {len(activities)} activit{'y' if len(activities) == 1 else 'ies'}*\n\n")
        
        for activity in activities:
            output.write(f"- {activity}\n")
        
        return output.getvalue()
    
    def format_table(
        self,
        headers: List[str],
        rows: List[List[str]]
    ) -> str:
        """
        Format data as a simple text table.
        
        Args:
            headers: Column headers
            rows: Data rows
            
        Returns:
            Formatted table string
        """
        if not rows:
            return "No data to display."
        
        # Calculate column widths
        col_widths = [len(h) for h in headers]
        for row in rows:
            for i, cell in enumerate(row):
                col_widths[i] = max(col_widths[i], len(str(cell)))
        
        output = StringIO()
        
        # Header row
        header_parts = []
        for i, header in enumerate(headers):
            header_parts.append(header.ljust(col_widths[i]))
        output.write(" | ".join(header_parts) + "\n")
        
        # Separator
        sep_parts = ["-" * width for width in col_widths]
        output.write("-+-".join(sep_parts) + "\n")
        
        # Data rows
        for row in rows:
            row_parts = []
            for i, cell in enumerate(row):
                row_parts.append(str(cell).ljust(col_widths[i]))
            output.write(" | ".join(row_parts) + "\n")
        
        return output.getvalue()
