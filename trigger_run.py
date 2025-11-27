"""Script to manually trigger a scraping run for a specific roaster.

The orchestrator execution is handled centrally in trigger_manual_run(),
which automatically detects the execution context and uses threading when needed.
"""
import asyncio
import sys
from src.orchestrator.run_manager import trigger_manual_run
from src.utils.logging import setup_logging

# Initialize logging
setup_logging()

async def main():
    roaster_id = "1816a3ab-1809-4a9f-a5a9-61e9edbfe721"
    
    print(f"Triggering manual run for roaster: {roaster_id}")
    
    try:
        run_id = await trigger_manual_run(
            roaster_id=roaster_id,
            user_id="manual_trigger"
        )
        
        print(f"✓ Run triggered successfully!")
        print(f"  Run ID: {run_id}")
        print(f"  Roaster ID: {roaster_id}")
        print(f"\n✓ Orchestrator started (handled automatically by trigger_manual_run).")
        print(f"  The script will exit, but scraping will continue in the background.")
        print(f"\nMonitor progress:")
        print(f"  - Log file: logs/icb_scraping.log")
        print(f"  - Database: scrape_runs table, run_id = {run_id}")
        
        # Give the background thread time to fully initialize its event loop and start processing
        # This prevents "interpreter shutdown" errors when the thread tries to make HTTP requests
        # We wait longer to ensure the thread has started its first operations
        print(f"\nWaiting 5 seconds for orchestrator thread to initialize and start...")
        await asyncio.sleep(5)
        
        print(f"✓ Script exiting. Orchestrator continues in background thread.")
        print(f"  Check logs/database for progress updates.")
        print(f"  Note: The background thread will continue running even after this script exits.")
        
        return run_id
    except ValueError as e:
        print(f"✗ Validation error: {e}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"✗ Failed to trigger run: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    run_id = asyncio.run(main())
    sys.exit(0)

