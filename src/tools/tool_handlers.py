"""
Tool handlers for Azure AI Foundry Agent.

Implements the execution logic for each tool, bridging the agent framework
with the existing PIM detection and activity tracking components.
"""

import logging
from typing import Dict, Any, List, Optional
from datetime import datetime

from scanner.pim_detector import PIMDetector, PIMActivation
from correlator.activity_tracker import ActivityTracker, UserActivity
from query.executor import QueryExecutor


logger = logging.getLogger(__name__)


class ToolHandlers:
    """Handles execution of tools for the AI Foundry agent."""
    
    def __init__(
        self,
        pim_detector: PIMDetector,
        activity_tracker: ActivityTracker,
        query_executor: QueryExecutor
    ):
        """
        Initialize tool handlers with required components.
        
        Args:
            pim_detector: PIM activation detector
            activity_tracker: User activity tracker
            query_executor: Query executor for custom queries
        """
        self.pim_detector = pim_detector
        self.activity_tracker = activity_tracker
        self.query_executor = query_executor
        self._recent_activations: List[PIMActivation] = []
    
    def handle_scan_pim_activations(self, lookback_hours: int = 24) -> Dict[str, Any]:
        """
        Handle PIM scan tool invocation.
        
        Args:
            lookback_hours: How many hours back to scan
            
        Returns:
            Dictionary with scan results
        """
        logger.info(f"Tool invoked: scan_pim_activations(lookback_hours={lookback_hours})")
        
        try:
            activations = self.pim_detector.scan_activations(lookback_hours)
            self._recent_activations = activations  # Store for potential follow-up queries
            
            if not activations:
                return {
                    "success": True,
                    "count": 0,
                    "message": f"No PIM activations found in the last {lookback_hours} hours.",
                    "activations": []
                }
            
            return {
                "success": True,
                "count": len(activations),
                "message": f"Found {len(activations)} PIM activation(s) in the last {lookback_hours} hours.",
                "activations": [
                    {
                        "user_email": a.user_principal,
                        "activation_time": a.activation_time.isoformat(),
                        "expiration_time": a.expiration_time.isoformat(),
                        "duration_hours": round((a.expiration_time - a.activation_time).total_seconds() / 3600, 1),
                        "is_self_authorized": a.is_self_authorized,
                        "reason": a.reason,
                        "correlation_id": a.correlation_id
                    }
                    for a in activations
                ]
            }
        except Exception as e:
            logger.error(f"Error in scan_pim_activations: {e}")
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to scan for PIM activations. Check logs for details."
            }
    
    def handle_get_user_activities(
        self,
        user_email: str,
        correlation_id: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Handle user activity query tool invocation.
        
        Args:
            user_email: Email of the user to track
            correlation_id: Optional correlation ID to find specific activation
            
        Returns:
            Dictionary with user activities
        """
        logger.info(f"Tool invoked: get_user_activities(user_email={user_email}, correlation_id={correlation_id})")
        
        try:
            # Find matching activation
            activation = self._find_activation(user_email, correlation_id)
            
            if not activation:
                return {
                    "success": False,
                    "message": f"No recent PIM activation found for {user_email}. Try running scan_pim_activations first.",
                    "activities": []
                }
            
            # Get activities for this activation
            activities = self.activity_tracker.get_user_activities(activation)
            
            if not activities:
                return {
                    "success": True,
                    "count": 0,
                    "message": f"No activities found for {user_email} during elevation period ({activation.activation_time.strftime('%Y-%m-%d %H:%M')} to {activation.expiration_time.strftime('%Y-%m-%d %H:%M')} UTC).",
                    "elevation_window": {
                        "start": activation.activation_time.isoformat(),
                        "end": activation.expiration_time.isoformat()
                    },
                    "activities": []
                }
            
            return {
                "success": True,
                "count": len(activities),
                "message": f"Found {len(activities)} activities for {user_email} during elevation.",
                "user_email": user_email,
                "elevation_window": {
                    "start": activation.activation_time.isoformat(),
                    "end": activation.expiration_time.isoformat(),
                    "duration_hours": round((activation.expiration_time - activation.activation_time).total_seconds() / 3600, 1)
                },
                "activities": [
                    {
                        "timestamp": act.timestamp.isoformat(),
                        "operation": act.operation,
                        "resource_group": act.resource_group,
                        "resource_provider": act.resource_provider,
                        "resource_id": act.resource_id,
                        "status": act.status
                    }
                    for act in activities
                ]
            }
        except Exception as e:
            logger.error(f"Error in get_user_activities: {e}")
            return {
                "success": False,
                "error": str(e),
                "message": f"Failed to get activities for {user_email}. Check logs for details."
            }
    
    def handle_query_log_analytics(
        self,
        query_description: str,
        time_range: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        Handle generic log analytics query tool invocation.
        
        Args:
            query_description: Natural language description of query
            time_range: Optional time range specification
            
        Returns:
            Dictionary with query results
        """
        logger.info(f"Tool invoked: query_log_analytics(query_description='{query_description}', time_range='{time_range}')")
        
        try:
            # Enhance query description with time range if provided
            enhanced_description = query_description
            if time_range:
                enhanced_description = f"{query_description} (time range: {time_range})"
            
            # Execute AI-generated query
            results = self.query_executor.execute_generated_query(
                task_description=enhanced_description
            )
            
            if not results:
                return {
                    "success": True,
                    "count": 0,
                    "message": "Query executed successfully but returned no results.",
                    "results": []
                }
            
            return {
                "success": True,
                "count": len(results),
                "message": f"Query returned {len(results)} result(s).",
                "results": results
            }
        except Exception as e:
            logger.error(f"Error in query_log_analytics: {e}")
            return {
                "success": False,
                "error": str(e),
                "message": "Failed to execute query. Check logs for details."
            }
    
    def _find_activation(
        self,
        user_email: str,
        correlation_id: Optional[str] = None
    ) -> Optional[PIMActivation]:
        """
        Find a PIM activation for a user.
        
        Args:
            user_email: User's email address
            correlation_id: Optional correlation ID to match
            
        Returns:
            PIMActivation object or None if not found
        """
        # Search in recently scanned activations
        for activation in self._recent_activations:
            if activation.user_principal.lower() == user_email.lower():
                if correlation_id is None or activation.correlation_id == correlation_id:
                    return activation
        
        # If not found in recent scan, try scanning last 24 hours
        logger.info(f"Activation not found in recent scan, searching last 24 hours for {user_email}")
        activations = self.pim_detector.scan_activations(24)
        
        for activation in activations:
            if activation.user_principal.lower() == user_email.lower():
                if correlation_id is None or activation.correlation_id == correlation_id:
                    return activation
        
        return None
