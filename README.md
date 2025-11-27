# ICB Scraping System v4

Automated coffee product discovery and data extraction system for Indian Coffee Beans platform.

## Overview

This system automatically discovers products from roaster websites (Shopify and WooCommerce platforms), extracts product data using LLM-based extraction, and stores structured data in Supabase. The system supports automated scheduling, monitoring dashboards, and error tracking.

## Features

- **Platform Adapters**: Support for Shopify and WooCommerce product discovery
- **LLM-Based Extraction**: Automated data extraction using DeepSeek API
- **Database Integration**: Supabase PostgreSQL with RPC functions
- **Scheduled Runs**: Automated scraping with APScheduler
- **Monitoring Dashboard**: Streamlit-based operational dashboard
- **Error Tracking**: Comprehensive error logging and alerting

## Prerequisites

- Python 3.11 or higher
- Supabase project with configured database schema
- DeepSeek API key (for LLM extraction)
- (Optional) Slack webhook URL for error alerts

## Setup Instructions

### 1. Clone the Repository

```bash
git clone <repository-url>
cd icb-scraping-v4
```

### 2. Create Virtual Environment

Create a virtual environment using Python 3.11 or higher:

```bash
python3.11 -m venv venv
```

On Windows:
```bash
python -m venv venv
```

### 3. Activate Virtual Environment

On Linux/Mac:
```bash
source venv/bin/activate
```

On Windows:
```bash
venv\Scripts\activate
```

### 4. Install Dependencies

Install all required Python packages:

```bash
pip install -r requirements.txt
```

### 5. Install Crawl4ai Browser Dependencies

Crawl4ai requires browser dependencies to be installed separately:

```bash
crawl4ai-setup
```

This will download and configure the necessary browser dependencies for HTML scraping.

### 6. Configure Environment Variables

Copy the example environment file and fill in your credentials:

```bash
cp .env.example .env
```

Edit `.env` and set the following required variables:

- `SUPABASE_URL`: Your Supabase project URL
- `SUPABASE_SERVICE_ROLE_KEY`: Your Supabase service role key
- `DEEPSEEK_API_KEY`: Your DeepSeek API key for LLM extraction

Optional variables:
- `SLACK_WEBHOOK_URL`: Slack webhook for error alerts
- `LOG_LEVEL`: Logging level (default: INFO)

### 7. Verify Installation

Test that all packages are installed correctly (this step assumes dependencies are already installed from step 4):

```bash
python -c "import supabase, crawl4ai, apscheduler, streamlit; print('All dependencies installed successfully')"
```

**Note:** If this command fails, ensure you've completed step 4 (installing dependencies) and that your virtual environment is activated.

## Project Structure

```
icb-scraping-v4/
├── src/                    # Source code
│   ├── adapters/          # Platform adapters (Shopify, WooCommerce)
│   ├── extractors/         # Data extraction and normalization
│   ├── scrapers/           # HTML scraping and verification
│   ├── database/           # Supabase client and RPC wrappers
│   ├── scheduler/          # APScheduler integration
│   ├── orchestrator/       # Main orchestration logic
│   ├── notifications/      # Slack notification integration
│   └── utils/              # Shared utilities (logging, error handling)
├── dashboard/              # Streamlit dashboard
│   ├── pages/              # Dashboard pages
│   └── components/         # Reusable components
├── tests/                  # Test suite
│   ├── unit/               # Unit tests
│   ├── integration/        # Integration tests
│   └── fixtures/           # Test fixtures
├── storage/                # Local storage
│   └── artifacts/          # HTML artifacts (gitignored)
├── config/                 # Configuration files
│   └── config.yaml         # YAML configuration
├── scripts/                # Utility scripts
├── samples/                # Sample API responses
├── docs/                   # Documentation
├── requirements.txt        # Python dependencies
├── pyproject.toml          # Project configuration
└── README.md               # This file
```

## Development

### Running Tests

Tests will be added in subsequent stories. The test structure is ready for pytest:

```bash
pytest tests/
```

### Code Style

- Follow PEP 8 style guidelines
- Use type hints for all functions
- Use structured logging (JSON format)
- Write docstrings for all modules, classes, and functions

## Architecture

The system follows a modular, adapter-based architecture:

- **Adapter Layer**: Platform-specific product discovery
- **Database Layer**: Supabase integration via RPC functions
- **Normalization Layer**: Data transformation utilities
- **Orchestration Layer**: Run management and scheduling
- **Monitoring Layer**: Dashboard and error tracking

## Documentation

- [Product Requirements Document](docs/prd.md)
- [Architecture Documentation](docs/architecture.md)
- [Database Schema](docs/db/tables.md)
- [Technical Specifications](docs/sprint-artifacts/tech-spec-epic-1.md)

## License

MIT License

## Support

For issues and questions, please refer to the project documentation or create an issue in the repository.

