"""
Kusto query executor with self-correction capability.

Executes Kusto queries against Log Analytics with automatic retry
and error correction using AI.
"""

import logging
from typing import Any, Dict, List, Optional
from datetime import datetime, timedelta
from azure.monitor.query import LogsQueryClient, LogsQueryStatus
from azure.core.exceptions import HttpResponseError

from .generator import QueryGenerator


logger = logging.getLogger(__name__)


class QueryExecutor:
    """
    Executes Kusto queries with self-correction retry logic.
    
    Implements Option C error handling: After 3 failed attempts,
    report failure with detailed logging and continue execution.
    """
    
    MAX_RETRIES = 3
    
    def __init__(
        self,
        logs_client: LogsQueryClient,
        query_generator: QueryGenerator,
        workspace_id: str
    ):
        """
        Initialize query executor.
        
        Args:
            logs_client: Authenticated Log Analytics client
            query_generator: Query generator for creating and fixing queries
            workspace_id: Log Analytics workspace ID
        """
        self.logs_client = logs_client
        self.query_generator = query_generator
        self.workspace_id = workspace_id
    
    def execute_query(
        self,
        query: str,
        timespan: Optional[timedelta] = None
    ) -> List[Dict[str, Any]]:
        """
        Execute a Kusto query with self-correction retry logic.
        
        Args:
            query: Kusto query to execute
            timespan: Not used - time filtering is done in the query itself with ago()
            
        Returns:
            List of row dictionaries from query results
            
        Raises:
            Exception: Only if all retry attempts are exhausted (Option C)
        """
        # Don't use timespan parameter - all time filtering happens in the query
        logger.info("Executing query (time filtering in query via ago() function)")
        
        for attempt in range(1, self.MAX_RETRIES + 1):
            try:
                logger.info(f"Executing query (attempt {attempt}/{self.MAX_RETRIES})")
                logger.debug(f"Query:\n{query}")
                
                # Execute query without timespan - time filtering is in the query itself
                response = self.logs_client.query_workspace(
                    workspace_id=self.workspace_id,
                    query=query,
                    timespan=None
                )
                
                # Check response status
                if response.status == LogsQueryStatus.PARTIAL:
                    logger.warning("Query returned partial results")
                    error_info = response.partial_error
                    logger.warning(f"Partial error: {error_info}")
                elif response.status == LogsQueryStatus.SUCCESS:
                    logger.info("✓ Query executed successfully")
                
                # Convert results to list of dictionaries
                results = self._process_results(response)
                logger.info(f"Query returned {len(results)} rows")
                
                return results
                
            except HttpResponseError as e:
                error_msg = str(e)
                logger.warning(f"Query failed (attempt {attempt}): {error_msg}")
                
                if attempt < self.MAX_RETRIES:
                    # Try to fix the query
                    try:
                        logger.info("Attempting to fix query with AI...")
                        query = self.query_generator.fix_query(
                            original_query=query,
                            error_message=error_msg,
                            attempt_number=attempt
                        )
                        logger.info(f"Generated corrected query for attempt {attempt + 1}")
                    except Exception as fix_error:
                        logger.error(f"Failed to generate fix: {fix_error}")
                        # Continue to next attempt with original query
                else:
                    # All retries exhausted - Option C: Report and continue
                    error_details = {
                        "query": query,
                        "error": error_msg,
                        "attempts": self.MAX_RETRIES
                    }
                    logger.error(
                        f"❌ Query execution failed after {self.MAX_RETRIES} attempts. "
                        f"Error: {error_msg}"
                    )
                    logger.error(f"Failed query:\n{query}")
                    
                    # Return empty results instead of crashing
                    return []
            
            except Exception as e:
                error_msg = str(e)
                logger.error(f"Unexpected error during query execution: {error_msg}")
                
                if attempt >= self.MAX_RETRIES:
                    logger.error(
                        f"❌ Query execution failed after {self.MAX_RETRIES} attempts. "
                        f"Error: {error_msg}"
                    )
                    # Return empty results instead of crashing
                    return []
        
        # Should not reach here, but safety fallback
        return []
    
    def execute_generated_query(
        self,
        task_description: str,
        timespan: Optional[timedelta] = None,
        context: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Generate and execute a query from natural language description.
        
        Args:
            task_description: Natural language description of query
            timespan: Optional timespan for the query
            context: Optional context for query generation
            
        Returns:
            List of row dictionaries from query results
        """
        try:
            # Generate query
            query = self.query_generator.generate_kusto_query(
                task_description=task_description,
                context=context
            )
            
            logger.info("=" * 80)
            logger.info("AI-GENERATED QUERY:")
            logger.info(query)
            logger.info("=" * 80)
            
            # Execute with retry logic
            return self.execute_query(query, timespan)
            
        except Exception as e:
            logger.error(f"Failed to generate and execute query: {e}")
            return []
    
    def _process_results(self, response) -> List[Dict[str, Any]]:
        """
        Convert query response to list of dictionaries.
        
        Args:
            response: LogsQueryResult from Azure
            
        Returns:
            List of dictionaries, one per row
        """
        if not response.tables:
            return []
        
        # Get first table (most queries return single table)
        table = response.tables[0]
        
        # Extract column names - handle both string and object columns
        columns = []
        for col in table.columns:
            if isinstance(col, str):
                columns.append(col)
            elif hasattr(col, 'name'):
                columns.append(col.name)
            else:
                # Fallback: convert to string
                columns.append(str(col))
        
        # Convert rows to dictionaries
        results = []
        for row in table.rows:
            row_dict = dict(zip(columns, row))
            results.append(row_dict)
        
        return results
