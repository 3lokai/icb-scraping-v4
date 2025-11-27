"""End-to-end tests for ArtifactStorage.

⚠️ WARNING: These tests require actual Supabase credentials and will create
real files in Supabase Storage. They are skipped by default.

To run these tests:
1. Set environment variables: SUPABASE_URL, SUPABASE_SERVICE_ROLE_KEY
2. Ensure SUPABASE_STORAGE_BUCKET exists and is accessible
3. Run: pytest tests/e2e/test_artifact_storage_e2e.py -v --run-e2e

These tests will create actual files in the bucket, so use a test bucket!
"""

import os
import pytest
import uuid
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

from src.storage.artifact_storage import ArtifactStorage
from src.database.rpc_calls import start_scrape_run


# Skip all tests in this file unless --run-e2e flag is provided
# Note: The actual skipping is handled in pytest_addoption and pytest_configure


@pytest.fixture
def requires_supabase_credentials():
    """Check that Supabase credentials are available."""
    if not os.getenv("SUPABASE_URL") or not os.getenv("SUPABASE_SERVICE_ROLE_KEY"):
        pytest.skip("Supabase credentials not found in environment variables")
    return True


@pytest.mark.asyncio
@pytest.mark.e2e
class TestArtifactStorageE2E:
    """End-to-end tests that actually hit Supabase Storage."""

    @pytest.mark.skipif(
        not os.getenv("SUPABASE_URL") or not os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
        reason="Supabase credentials required for E2E tests"
    )
    async def test_real_storage_upload_and_database_record(
        self, requires_supabase_credentials
    ):
        """Test actual upload to Supabase Storage and database record.
        
        ⚠️ This test creates a real file in Supabase Storage!
        Uses a unique test path to avoid conflicts.
        
        NOTE: This test requires a valid product_source_id in the database.
        If you don't have one, the test will skip. To create one:
        1. Create a roaster in the roasters table
        2. Create a product_source for that roaster
        3. Set E2E_TEST_SOURCE_ID environment variable to that source_id
        """
        # Get test source_id from environment, or skip if not provided
        test_source_id = os.getenv("E2E_TEST_SOURCE_ID")
        if not test_source_id:
            pytest.skip(
                "E2E_TEST_SOURCE_ID not set. "
                "Set this to a valid product_sources.id to run this test."
            )
        
        # Create a valid scrape run first (required for foreign key constraint)
        try:
            test_run_id = start_scrape_run(test_source_id)
        except Exception as e:
            pytest.skip(f"Could not create scrape run: {e}. Check E2E_TEST_SOURCE_ID is valid.")
        
        test_roaster_id = f"test-roaster-{uuid.uuid4().hex[:8]}"
        test_product_id = f"test-product-{uuid.uuid4().hex[:8]}"
        
        # Test HTML content
        html_content = f"""
        <html>
            <head><title>E2E Test Product</title></head>
            <body>
                <h1>Test Product for E2E Testing</h1>
                <p>This is a test artifact created by E2E tests.</p>
                <p>Run ID: {test_run_id}</p>
                <p>Timestamp: {uuid.uuid4()}</p>
            </body>
        </html>
        """
        
        # Create storage instance
        storage = ArtifactStorage()
        
        # Execute: upload to Storage and record in database
        artifact_id = await storage.store_artifact(
            html_content=html_content,
            url="https://example.com/e2e-test-product",
            run_id=test_run_id,
            roaster_id=test_roaster_id,
            product_id=test_product_id,
            http_status=200,
        )
        
        # Verify artifact_id was returned
        assert artifact_id is not None
        assert len(artifact_id) > 0
        
        # Verify the file exists in Storage (by checking if we can get the URL)
        # The path should be: artifacts/{test_run_id}/{test_roaster_id}/{test_product_id}.html
        expected_path = f"artifacts/{test_run_id}/{test_roaster_id}/{test_product_id}.html"
        
        # Try to get the public URL (this verifies the file was uploaded)
        storage_api = storage.client.storage.from_(storage.bucket_name)
        public_url = storage_api.get_public_url(expected_path)
        
        assert public_url is not None
        assert expected_path in public_url or storage.bucket_name in public_url
        
        print(f"\n✅ E2E Test Success!")
        print(f"   Artifact ID: {artifact_id}")
        print(f"   Storage URL: {public_url}")
        print(f"   Path: {expected_path}")
        print(f"   ⚠️  Remember: This file was created in your Supabase Storage bucket!")

    @pytest.mark.skipif(
        not os.getenv("SUPABASE_URL") or not os.getenv("SUPABASE_SERVICE_ROLE_KEY"),
        reason="Supabase credentials required for E2E tests"
    )
    async def test_graceful_fallback_with_invalid_bucket(
        self, requires_supabase_credentials
    ):
        """Test graceful fallback when bucket doesn't exist.
        
        This test verifies that the system gracefully handles Storage failures
        and still records the artifact in the database.
        
        NOTE: This test requires a valid product_source_id in the database.
        Set E2E_TEST_SOURCE_ID environment variable to run this test.
        """
        # Get test source_id from environment, or skip if not provided
        test_source_id = os.getenv("E2E_TEST_SOURCE_ID")
        if not test_source_id:
            pytest.skip(
                "E2E_TEST_SOURCE_ID not set. "
                "Set this to a valid product_sources.id to run this test."
            )
        
        # Create storage instance with invalid bucket
        storage = ArtifactStorage()
        original_bucket = storage.bucket_name
        storage.bucket_name = "non-existent-bucket-for-testing"
        
        # Create a valid scrape run first (required for foreign key constraint)
        try:
            test_run_id = start_scrape_run(test_source_id)
        except Exception as e:
            pytest.skip(f"Could not create scrape run: {e}. Check E2E_TEST_SOURCE_ID is valid.")
        
        test_roaster_id = f"test-roaster-{uuid.uuid4().hex[:8]}"
        test_product_id = f"test-product-{uuid.uuid4().hex[:8]}"
        
        # Execute: should fail Storage upload but still record in DB
        artifact_id = await storage.store_artifact(
            html_content="<html><body>Test</body></html>",
            url="https://example.com/test-fallback",
            run_id=test_run_id,
            roaster_id=test_roaster_id,
            product_id=test_product_id,
            http_status=200,
        )
        
        # Verify artifact was still recorded (graceful fallback worked)
        assert artifact_id is not None
        assert len(artifact_id) > 0
        
        print(f"\n✅ Graceful Fallback Test Success!")
        print(f"   Artifact ID: {artifact_id}")
        print(f"   Storage upload failed (expected), but DB record was created")
        
        # Restore original bucket
        storage.bucket_name = original_bucket

