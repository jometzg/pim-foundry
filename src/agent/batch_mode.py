"""
Batch mode execution for automated PIM scanning.

Runs non-interactive scan and report generation suitable for
scheduled execution and CI/CD pipelines.
"""

import logging
from datetime import datetime

from config.settings import Settings
from config.auth import AzureAuthenticator
from query.generator import QueryGenerator
from query.executor import QueryExecutor
from scanner.pim_detector import PIMDetector
from correlator.activity_tracker import ActivityTracker
from report.formatter import ReportFormatter


logger = logging.getLogger(__name__)


class BatchMode:
    """Executes automated PIM scanning in batch mode."""
    
    def __init__(self, settings: Settings):
        """
        Initialize batch mode.
        
        Args:
            settings: Application settings
        """
        self.settings = settings
        self.auth = AzureAuthenticator(settings)
    
    def execute(self) -> None:
        """
        Execute batch mode: scan PIM activations and generate report.
        
        This method:
        1. Validates Azure connectivity
        2. Scans for PIM activations (last 24 hours)
        3. Retrieves activities for each elevated user
        4. Generates and prints markdown report
        5. Exits with appropriate status code
        """
        logger.info("Starting batch mode execution")
        print("🔍 Azure PIM Activity Audit Agent - Batch Mode\n")
        
        try:
            # Validate connectivity
            print("Validating Azure connectivity...")
            self.auth.validate_connectivity()
            print("✓ Connected to Azure services\n")
            
            # Initialize components
            query_gen = QueryGenerator(
                self.auth.openai_client,
                self.settings.azure_openai_deployment
            )
            executor = QueryExecutor(
                self.auth.logs_client,
                query_gen,
                self.settings.log_analytics_workspace_id
            )
            pim_detector = PIMDetector(executor)
            activity_tracker = ActivityTracker(executor)
            formatter = ReportFormatter()
            
            # Scan for PIM activations
            print("📊 Scanning for PIM activations (last 14 days)...\n")
            activations = pim_detector.scan_activations(lookback_hours=336)  # 14 days
            
            if not activations:
                print("✓ No PIM activations found in the last 14 days.\n")
                logger.info("Batch mode completed - no activations found")
                return
            
            print(f"✓ Found {len(activations)} elevated user(s)\n")
            
            # Get activities for each user
            print("🔎 Retrieving activities for elevated users...\n")
            activities_map = {}
            
            for activation in activations:
                activities = activity_tracker.get_user_activities(activation)
                activities_map[activation.user_principal] = activities
                print(f"  ✓ {activation.user_principal}: {len(activities)} activities")
            
            print()
            
            # Generate report
            print("=" * 80)
            print()
            report = formatter.generate_pim_report(activations, activities_map)
            print(report)
            print("=" * 80)
            print()
            
            logger.info("Batch mode completed successfully")
            print("✅ Batch scan complete\n")
            
        except KeyboardInterrupt:
            logger.info("Batch mode interrupted by user")
            print("\n\n⚠️ Scan interrupted by user\n")
            raise
        
        except Exception as e:
            logger.exception("Batch mode execution failed")
            print(f"\n❌ Error: {e}\n")
            raise
