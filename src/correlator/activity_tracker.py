"""
User activity correlation and tracking.

Tracks Azure resource changes made by PIM-elevated users during
their elevation windows.
"""

import logging
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import List, Dict, Any

from query.executor import QueryExecutor
from scanner.pim_detector import PIMActivation


logger = logging.getLogger(__name__)


@dataclass
class UserActivity:
    """Represents a single Azure activity by a user."""
    
    timestamp: datetime
    resource_group: str
    resource_provider: str
    resource_id: str
    status: str
    operation: str
    
    def __str__(self) -> str:
        """Format activity as readable string."""
        return (
            f"[{self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}] "
            f"{self.operation} on {self.resource_id or 'N/A'} ({self.status})"
        )


class ActivityTracker:
    """Tracks and correlates user activities during PIM elevation periods."""
    
    def __init__(self, query_executor: QueryExecutor):
        """
        Initialize activity tracker.
        
        Args:
            query_executor: Query executor for running Kusto queries
        """
        self.executor = query_executor
    
    def get_user_activities(
        self,
        activation: PIMActivation
    ) -> List[UserActivity]:
        """
        Get all activities for a user during their PIM elevation window.
        
        Args:
            activation: PIMActivation object with user and time window
            
        Returns:
            List of UserActivity objects, chronologically ordered
        """
        logger.info(
            f"Querying activities for {activation.user_principal} "
            f"from {activation.activation_time} to {activation.expiration_time}"
        )
        
        # Calculate time range for the query
        duration = activation.expiration_time - activation.activation_time
        duration_hours = duration.total_seconds() / 3600
        
        logger.info(f"Querying activities from {duration_hours:.1f} hours ago (duration: {duration_hours:.1f}h)")
        
        # Use AI to generate query with time filter in the query itself
        task_description = f"""
        Query the AzureActivity table to find all actions performed by user '{activation.user_principal}' in the last {duration_hours:.0f} hours.
        
        Requirements:
        1. Filter by TimeGenerated >= ago({duration_hours:.0f}h) to look back {duration_hours:.0f} hours
        2. Filter by Caller == "{activation.user_principal}"
        3. Include: TimeGenerated, Caller, ResourceGroup, ResourceProvider, ResourceId, OperationNameValue, ActivityStatusValue
        4. Order by TimeGenerated ascending
        """
        
        # Execute AI-generated query with self-correction
        results = self.executor.execute_generated_query(
            task_description=task_description
        )
        
        if not results:
            logger.info(f"No activities found for {activation.user_principal}")
            return []
        
        # Process results into UserActivity objects
        activities = self._process_activity_results(results)
        
        logger.info(
            f"Found {len(activities)} activit{'y' if len(activities) == 1 else 'ies'} "
            f"for {activation.user_principal}"
        )
        return activities
    
    def get_activities_by_upn(
        self,
        user_principal: str,
        start_time: datetime,
        end_time: datetime
    ) -> List[UserActivity]:
        """
        Get activities for a specific user by UPN and time range.
        
        Args:
            user_principal: User principal name (email)
            start_time: Start of time window
            end_time: End of time window
            
        Returns:
            List of UserActivity objects
        """
        logger.info(
            f"Querying activities for {user_principal} "
            f"from {start_time} to {end_time}"
        )
        
        # Calculate time range for the query
        duration = end_time - start_time
        duration_hours = duration.total_seconds() / 3600
        
        logger.info(f"Querying activities from {duration_hours:.1f} hours ago (duration: {duration_hours:.1f}h)")
        
        # Use AI to generate query with time filter in the query itself
        task_description = f"""
        Query the AzureActivity table to find all actions performed by user '{user_principal}' in the last {duration_hours:.0f} hours.
        
        Requirements:
        1. Filter by TimeGenerated >= ago({duration_hours:.0f}h) to look back {duration_hours:.0f} hours
        2. Filter by Caller == "{user_principal}"
        3. Include: TimeGenerated, Caller, ResourceGroup, ResourceProvider, ResourceId, OperationNameValue, ActivityStatusValue
        4. Order by TimeGenerated ascending
        """
        
        # Execute AI-generated query with self-correction
        results = self.executor.execute_generated_query(
            task_description=task_description
        )
        
        if not results:
            logger.info(f"No activities found for {user_principal}")
            return []
        
        # Process results
        activities = self._process_activity_results(results)
        
        logger.info(f"Found {len(activities)} activities for {user_principal}")
        return activities
    
    # Note: Queries are now dynamically generated by Azure OpenAI
    # instead of being hardcoded. See get_user_activities() and get_activities_by_upn() methods.
    
    def _process_activity_results(
        self,
        results: List[Dict[str, Any]]
    ) -> List[UserActivity]:
        """
        Process query results into UserActivity objects.
        
        Args:
            results: Raw query results
            
        Returns:
            List of UserActivity objects
        """
        activities = []
        
        for row in results:
            try:
                activity = self._create_activity_from_row(row)
                if activity:
                    activities.append(activity)
            except Exception as e:
                logger.warning(f"Failed to process activity row: {e}")
                logger.debug(f"Problematic row: {row}")
                continue
        
        return activities
    
    def _create_activity_from_row(
        self,
        row: Dict[str, Any]
    ) -> UserActivity:
        """
        Create UserActivity object from a row.
        
        Args:
            row: Single result row
            
        Returns:
            UserActivity object
        """
        timestamp = row.get("TimeGenerated")
        if not isinstance(timestamp, datetime):
            # Try to parse if it's a string
            if isinstance(timestamp, str):
                timestamp = datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
            else:
                raise ValueError(f"Invalid timestamp: {timestamp}")
        
        return UserActivity(
            timestamp=timestamp,
            resource_group=row.get("ResourceGroup", "N/A") or "N/A",
            resource_provider=row.get("ResourceProvider", "N/A") or "N/A",
            resource_id=row.get("ResourceId", "N/A") or "N/A",
            status=row.get("ActivityStatusValue", "Unknown") or "Unknown",
            operation=row.get("OperationNameValue", "Unknown") or "Unknown"
        )
