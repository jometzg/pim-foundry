#!/usr/bin/env python3
"""
Azure PIM Activity Audit Agent - Main Entry Point

This agent monitors Azure Privileged Identity Management (PIM) activations
and correlates user activity during elevation periods using Azure AI Foundry.
"""

import argparse
import sys
import logging
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from config.settings import Settings, validate_settings
from agent.chat_interface import ChatInterface
from agent.batch_mode import BatchMode


def setup_logging(log_level: str = "INFO"):
    """Configure logging for the application."""
    logging.basicConfig(
        level=getattr(logging, log_level.upper(), logging.INFO),
        format="%(asctime)s - %(name)s - %(levelname)s - %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S"
    )


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Azure PIM Activity Audit Agent",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Interactive chat mode (default)
  python main.py
  
  # Batch mode for automated scanning
  python main.py --mode batch
        """
    )
    
    parser.add_argument(
        "--mode",
        choices=["chat", "batch"],
        default="chat",
        help="Execution mode: 'chat' for interactive, 'batch' for automated scanning"
    )
    
    return parser.parse_args()


def main():
    """Main entry point for the PIM Activity Audit Agent."""
    args = parse_arguments()
    
    # Load and validate settings
    try:
        settings = Settings.load()
        setup_logging(settings.log_level)
        validate_settings(settings)
    except Exception as e:
        print(f"❌ Configuration Error: {e}", file=sys.stderr)
        print("\nPlease ensure your .env file is configured correctly.", file=sys.stderr)
        print("See .env.template for required variables.", file=sys.stderr)
        sys.exit(1)
    
    logger = logging.getLogger(__name__)
    logger.info(f"Starting PIM Activity Audit Agent in {args.mode} mode")
    
    try:
        if args.mode == "batch":
            # Run batch mode
            batch = BatchMode(settings)
            batch.execute()
        else:
            # Run interactive chat mode
            chat = ChatInterface(settings)
            chat.run()
    except KeyboardInterrupt:
        logger.info("Agent interrupted by user")
        print("\n\n👋 Goodbye!")
        sys.exit(0)
    except Exception as e:
        logger.exception("Fatal error occurred")
        print(f"\n❌ Fatal Error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
