# Runbook
## Azure PIM Activity Audit Agent

**Document Version**: 1.0  
**Date**: February 6, 2026  
**Audience**: Developers, Operators, SREs

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Building and Running Locally](#building-and-running-locally)
3. [Common Commands](#common-commands)
4. [Configuration](#configuration)
5. [Testing](#testing)
6. [Troubleshooting](#troubleshooting)
7. [Known Issues and Tech Debt](#known-issues-and-tech-debt)
8. [Operational Notes](#operational-notes)

---

## Quick Start

### Prerequisites Check

```bash
# Verify Python version (must be 3.11+)
python --version
# Expected: Python 3.11.x or higher

# Verify Azure CLI installed and logged in
az --version
az account show
# Should show your Azure subscription details
```

### 5-Minute Setup

```bash
# 1. Navigate to project
cd pim-foundry

# 2. Create virtual environment
python -m venv venv

# 3. Activate virtual environment
# Windows:
venv\Scripts\activate
# Linux/macOS:
source venv/bin/activate

# 4. Install dependencies
pip install -r requirements.txt

# 5. Configure environment
cp .env.template .env
# Edit .env with your Azure resource details:
#   AZURE_OPENAI_ENDPOINT=https://your-openai.openai.azure.com
#   LOG_ANALYTICS_WORKSPACE_ID=your-workspace-guid

# 6. Run tests (optional, to verify setup)
pytest tests/ -v

# 7. Start the agent
python main.py
```

**Expected Output**:
```
2026-02-06 10:00:00 - root - INFO - Azure PIM Activity Audit Agent
🤖 PIM Activity Audit Agent
Type 'scan' to detect PIM activations, ask questions, or 'exit' to quit.

> 
```

---

## Building and Running Locally

### Virtual Environment Setup

**Why virtual environment?**
- Isolates dependencies from system Python
- Prevents version conflicts
- Required for reproducible builds

```bash
# Create venv (one-time)
python -m venv venv

# Activate (required for every new terminal session)
# Windows PowerShell:
venv\Scripts\Activate.ps1
# Windows CMD:
venv\Scripts\activate.bat
# Linux/macOS/Git Bash:
source venv/bin/activate

# Verify activation (should show venv path)
which python  # Linux/macOS
where python  # Windows
```

### Dependency Installation

```bash
# Standard install
pip install -r requirements.txt

# Development install (includes test dependencies)
pip install -r requirements.txt

# Verify installation
pip list | grep azure
# Should show: azure-identity, azure-monitor-query, etc.
```

### Configuration Files

#### `.env` File (Required)

```bash
# Copy template
cp .env.template .env

# Edit with your values
nano .env  # or use any editor
```

**Required Variables**:
```bash
# Azure OpenAI endpoint (find in Azure Portal → OpenAI resource)
AZURE_OPENAI_ENDPOINT=https://your-openai-resource.openai.azure.com

# Log Analytics workspace GUID (find in Azure Portal → Log Analytics → Properties)
LOG_ANALYTICS_WORKSPACE_ID=1c638e52-d119-4550-86c0-20f810450c90

# Optional (defaults shown)
AZURE_OPENAI_DEPLOYMENT=gpt-4  # Your GPT-4 deployment name
LOG_LEVEL=INFO                 # DEBUG, INFO, WARNING, ERROR, CRITICAL
```

**Finding Resource IDs**:
```bash
# Get OpenAI endpoint
az cognitiveservices account show \
  --name your-openai-resource \
  --resource-group your-rg \
  --query properties.endpoint -o tsv

# Get Log Analytics workspace ID
az monitor log-analytics workspace show \
  --workspace-name your-workspace \
  --resource-group your-rg \
  --query customerId -o tsv
```

### Running Modes

#### Interactive Chat Mode (Default)

```bash
python main.py
# or
python main.py --mode chat
```

**Use Cases**:
- Ad-hoc investigations
- Interactive queries
- Development and testing
- Learning the system

**Example Session**:
```
> scan
📊 Scanning for PIM activations in last 24 hours...
Found 2 elevated users:
1. 👤 Who: john.doe@contoso.com
   ⏰ Activated: 2026-02-06 10:00:00

> what did john.doe@contoso.com do?
📋 Activities for john.doe@contoso.com:
- [10:05:00] Created resource group 'rg-temp'
- [10:10:00] Deployed App Service 'app-web-prod'

> exit
👋 Goodbye!
```

#### Batch Mode (Automated)

```bash
python main.py --mode batch
```

**Output**: Markdown report to stdout

**Use Cases**:
- Scheduled reports (cron jobs)
- CI/CD pipelines
- Log aggregation systems
- Non-interactive monitoring

**Example Cron Job**:
```bash
# Run every 6 hours, append to log file
0 */6 * * * cd /app/pim-foundry && /app/pim-foundry/venv/bin/python main.py --mode batch >> /var/log/pim-audit.log 2>&1
```

**Example Windows Task Scheduler**:
```powershell
# Create scheduled task (run as SYSTEM with Managed Identity)
$action = New-ScheduledTaskAction -Execute "C:\app\pim-foundry\venv\Scripts\python.exe" -Argument "C:\app\pim-foundry\main.py --mode batch" -WorkingDirectory "C:\app\pim-foundry"
$trigger = New-ScheduledTaskTrigger -Daily -At 6am
Register-ScheduledTask -TaskName "PIM-Audit" -Action $action -Trigger $trigger -RunLevel Highest
```

---

## Common Commands

### Chat Mode Commands

| Command | Description | Example |
|---------|-------------|---------|
| `scan` | Scan for PIM activations (default 24h) | `scan` |
| `scan last X hours` | Scan with custom time range | `scan last 48 hours` |
| `scan last X days` | Scan with day-based range | `scan last 7 days` |
| `activities for <user>` | Get user activities | `activities for john@contoso.com` |
| `history` | Show conversation history | `history` |
| `help` | Show available commands | `help` |
| `exit` / `quit` | Exit the agent | `exit` |
| Any other text | Generic KQL query (AI interprets) | `show me failed logins` |

### Development Commands

```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_pim_detector.py -v

# Run with coverage report
pytest tests/ --cov=src --cov-report=html
# View report: open htmlcov/index.html

# Run tests in watch mode (re-run on file change)
pip install pytest-watch
ptw tests/

# Collect tests without running
pytest tests/ --collect-only
```

### Debugging Commands

```bash
# Run with debug logging
LOG_LEVEL=DEBUG python main.py

# Run with verbose Azure SDK logging
export AZURE_LOG_LEVEL=DEBUG  # Linux/macOS
$env:AZURE_LOG_LEVEL="DEBUG"  # Windows PowerShell
python main.py

# Test authentication only
python -c "from src.config.auth import AzureAuthenticator; from src.config.settings import Settings; auth = AzureAuthenticator(Settings.load()); print(auth.credential)"

# Test query generation only
python -c "from src.query.generator import QueryGenerator; from src.config.auth import AzureAuthenticator; from src.config.settings import Settings; auth = AzureAuthenticator(Settings.load()); gen = QueryGenerator(auth.openai_client, 'gpt-4'); print(gen.generate_kusto_query('Show me AuditLogs from last 1 day'))"
```

### Maintenance Commands

```bash
# Update dependencies
pip install --upgrade -r requirements.txt

# Check for security vulnerabilities
pip install safety
safety check

# Check for outdated packages
pip list --outdated

# Clean generated files
rm -rf __pycache__ .pytest_cache htmlcov .coverage
find . -type d -name "__pycache__" -exec rm -rf {} +  # Linux/macOS
```

---

## Configuration

### Azure Permissions Setup

#### For Local Development (Azure CLI)

```bash
# Login to Azure
az login

# Set subscription
az account set --subscription "your-subscription-id"

# Assign permissions (requires Owner role)
# For yourself:
USER_PRINCIPAL=$(az ad signed-in-user show --query id -o tsv)

# OpenAI Reader role
az role assignment create \
  --assignee $USER_PRINCIPAL \
  --role "Cognitive Services OpenAI User" \
  --scope "/subscriptions/{sub-id}/resourceGroups/{rg}/providers/Microsoft.CognitiveServices/accounts/{openai-name}"

# Log Analytics Reader role
az role assignment create \
  --assignee $USER_PRINCIPAL \
  --role "Log Analytics Reader" \
  --scope "/subscriptions/{sub-id}/resourceGroups/{rg}/providers/Microsoft.OperationalInsights/workspaces/{workspace-name}"
```

#### For Azure VM (Managed Identity)

```bash
# Create VM with system-assigned managed identity
az vm identity assign --name your-vm --resource-group your-rg

# Get managed identity principal ID
IDENTITY_ID=$(az vm identity show --name your-vm --resource-group your-rg --query principalId -o tsv)

# Assign roles (same as above, but use $IDENTITY_ID as assignee)
az role assignment create --assignee $IDENTITY_ID --role "Cognitive Services OpenAI User" --scope "..."
az role assignment create --assignee $IDENTITY_ID --role "Log Analytics Reader" --scope "..."
```

### Environment Variables Reference

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `AZURE_OPENAI_ENDPOINT` | ✅ Yes | None | Full URL to Azure OpenAI resource |
| `LOG_ANALYTICS_WORKSPACE_ID` | ✅ Yes | None | GUID of Log Analytics workspace |
| `AZURE_OPENAI_DEPLOYMENT` | No | `gpt-4` | Name of GPT-4 deployment |
| `LOG_LEVEL` | No | `INFO` | Logging verbosity |
| `AZURE_CLIENT_ID` | No | Auto | Service principal client ID (if using SP auth) |
| `AZURE_CLIENT_SECRET` | No | Auto | Service principal secret (if using SP auth) |
| `AZURE_TENANT_ID` | No | Auto | Azure AD tenant ID (if using SP auth) |

### Log Level Configuration

```bash
# .env file
LOG_LEVEL=DEBUG  # Most verbose
LOG_LEVEL=INFO   # Standard (default)
LOG_LEVEL=WARNING  # Warnings and errors only
LOG_LEVEL=ERROR  # Errors only
```

**Log Levels Explained**:
- **DEBUG**: Query text, row-by-row processing, all API calls
- **INFO**: Query execution, result counts, commands (recommended)
- **WARNING**: Missing fields, fallback behavior, query retries
- **ERROR**: Query failures, authentication errors

---

## Testing

### Running Tests

```bash
# Run all tests (23 tests, ~1-2 seconds)
pytest tests/ -v

# Expected output:
# tests/test_config.py::test_load_settings_success PASSED
# tests/test_config.py::test_validate_settings_valid PASSED
# ...
# ========================== 23 passed in 1.52s ==========================
```

### Test Structure

```
tests/
├── conftest.py              # Shared fixtures (mock Azure services)
├── test_config.py           # Settings and validation (8 tests)
├── test_pim_detector.py     # PIM detection logic (6 tests)
└── test_formatter.py        # Report formatting (9 tests)
```

### Mocking Strategy

All tests use mocks (no real Azure services required):
- Azure OpenAI responses: Hardcoded KQL queries
- Log Analytics results: Sample JSON data
- Authentication: Fake credentials

**No Azure credentials needed for tests** ✅

### Running Specific Tests

```bash
# Run single test file
pytest tests/test_config.py -v

# Run single test function
pytest tests/test_config.py::test_load_settings_success -v

# Run tests matching pattern
pytest tests/ -k "pim" -v  # Runs all PIM-related tests

# Run with markers (if defined)
pytest tests/ -m "unit" -v
```

### Coverage Report

```bash
# Generate HTML coverage report
pytest tests/ --cov=src --cov-report=html

# Open report
# Windows:
start htmlcov\index.html
# Linux:
xdg-open htmlcov/index.html
# macOS:
open htmlcov/index.html
```

**Current Coverage**: ~85% (query generation not covered - uses real AI)

---

## Troubleshooting

### Common Errors

#### 1. Authentication Failures

**Error**:
```
azure.core.exceptions.ClientAuthenticationError: Authentication failed
```

**Solutions**:

```bash
# Check Azure CLI login
az account show
# If not logged in:
az login

# Check subscription
az account list --output table
az account set --subscription "your-subscription"

# Verify permissions
az role assignment list --assignee $(az ad signed-in-user show --query id -o tsv) --output table

# Clear credential cache
rm -rf ~/.azure/  # Linux/macOS
del /s /q %USERPROFILE%\.azure\  # Windows
az login
```

#### 2. Module Import Errors

**Error**:
```
ModuleNotFoundError: No module named 'azure'
```

**Solutions**:

```bash
# Check if venv is activated
# Should see (venv) in prompt
# If not:
source venv/bin/activate  # Linux/macOS
venv\Scripts\activate      # Windows

# Reinstall dependencies
pip install -r requirements.txt

# Verify installation
pip show azure-identity
```

#### 3. Configuration Missing

**Error**:
```
ValueError: AZURE_OPENAI_ENDPOINT environment variable is required
```

**Solutions**:

```bash
# Check if .env file exists
ls -la .env  # Linux/macOS
dir .env     # Windows

# If missing, copy template
cp .env.template .env

# Edit .env file
nano .env  # or use your editor

# Verify values
cat .env  # Linux/macOS
type .env  # Windows

# Check if .env is loaded
python -c "from src.config.settings import Settings; print(Settings.load())"
```

#### 4. Query Generation Failures

**Error**:
```
ERROR - Query failed after 3 retries: [error details]
```

**Solutions**:

```bash
# Check Azure OpenAI deployment exists
az cognitiveservices account deployment list \
  --name your-openai-resource \
  --resource-group your-rg

# Verify deployment name matches .env
# AZURE_OPENAI_DEPLOYMENT=gpt-4  (must match deployment in Azure)

# Test API connectivity
curl -X POST "https://your-openai.openai.azure.com/openai/deployments/gpt-4/chat/completions?api-version=2024-02-15-preview" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer $(az account get-access-token --resource https://cognitiveservices.azure.com --query accessToken -o tsv)" \
  -d '{"messages":[{"role":"user","content":"test"}]}'

# Enable debug logging
LOG_LEVEL=DEBUG python main.py
```

#### 5. No Results Found (But Query Succeeds)

**Symptoms**:
- Query executes without error
- Returns 0 results
- Expected to find PIM activations

**Diagnostic Steps**:

```bash
# 1. Check if data exists in Log Analytics
# Open Azure Portal → Log Analytics → Run query:
AuditLogs
| where TimeGenerated >= ago(7d)
| where OperationName contains "PIM"
| count

# If count is 0:
#   - No PIM activations in this timeframe
#   - Check AuditLogs table exists and has data
#   - Verify diagnostic settings are enabled for PIM

# 2. Check generated query
# Run with DEBUG logging to see actual KQL query
LOG_LEVEL=DEBUG python main.py
# Look for: "Generated query: ..." in logs
# Copy query to Azure Portal and test manually

# 3. Check field extraction
# Verify InitiatedBy field structure:
AuditLogs
| where OperationName contains "PIM"
| take 1
| project InitiatedBy
```

### Performance Issues

#### Slow Query Generation (>5 seconds)

**Possible Causes**:
- Azure OpenAI throttling (429 errors)
- Network latency to Azure
- Large conversation history (many tokens)

**Solutions**:

```bash
# 1. Check for throttling in logs
LOG_LEVEL=DEBUG python main.py
# Look for: "429 Too Many Requests"

# 2. Reduce conversation history size
# Edit src/agent/chat_interface.py
MAX_HISTORY = 3  # Instead of 5

# 3. Check network latency
ping your-openai-resource.openai.azure.com

# 4. Use different Azure OpenAI region (if available)
# Update AZURE_OPENAI_ENDPOINT in .env
```

#### Slow Log Analytics Queries (>10 seconds)

**Possible Causes**:
- Large data volume in workspace
- Complex query patterns
- Log Analytics performance tier

**Solutions**:

```bash
# 1. Check query complexity
# Look for generated query in debug logs
# Optimize if needed (reduce time range, add filters)

# 2. Check workspace performance tier
az monitor log-analytics workspace show \
  --name your-workspace \
  --resource-group your-rg \
  --query sku

# 3. Add indices (if supported)
# Some tables support custom indexing

# 4. Reduce query scope
# Use shorter time ranges (e.g., 24 hours instead of 7 days)
```

### Debugging Workflow

```bash
# 1. Enable debug logging
export LOG_LEVEL=DEBUG  # Linux/macOS
$env:LOG_LEVEL="DEBUG"  # Windows PowerShell

# 2. Run with verbose output
python main.py 2>&1 | tee debug.log

# 3. Check generated queries
grep "Generated query:" debug.log

# 4. Check API calls
grep "azure.core" debug.log

# 5. Isolate component
# Test query generation alone:
python -c "
from src.config.auth import AzureAuthenticator
from src.config.settings import Settings
from src.query.generator import QueryGenerator

settings = Settings.load()
auth = AzureAuthenticator(settings)
gen = QueryGenerator(auth.openai_client, settings.azure_openai_deployment)
query = gen.generate_kusto_query('Find PIM activations in last 1 day')
print(query)
"
```

---

## Known Issues and Tech Debt

### Current Known Issues

#### 1. InitiatedBy Field Extraction (RESOLVED)

**Issue**: AuditLogs `InitiatedBy` field is complex nested JSON

**Status**: ✅ Fixed in v1.0 (extracts `InitiatedBy.user.userPrincipalName`)

**Workaround**: None needed (resolved)

---

#### 2. Conversation History Lost on Restart

**Issue**: Conversation context not persisted, lost when agent restarts

**Impact**: Medium
- Users must start fresh investigations
- Cannot resume previous sessions

**Status**: ⚠️ By Design (in-memory storage)

**Workaround**: None (future enhancement)

**Tracking**: Could add persistent storage (database) in future

---

#### 3. Sequential Query Execution (Not Parallelized)

**Issue**: Queries execute one at a time (synchronous)

**Impact**: Low
- Slower for batch mode with many users
- Not a problem for interactive mode

**Status**: ⚠️ Tech Debt

**Workaround**: None

**Future Fix**: Use `asyncio` for concurrent query execution

---

#### 4. No Query Result Caching

**Issue**: Each query regenerated by AI (even identical queries)

**Impact**: Low
- Higher AI costs
- Slower response for repeated queries

**Status**: ⚠️ Tech Debt

**Workaround**: None

**Future Fix**: Implement query plan cache (hash task description → cached query)

---

#### 5. AI-Generated Queries May Be Unpredictable

**Issue**: AI might generate unexpected queries for ambiguous requests

**Impact**: Low
- Mitigated by structured prompts
- Temperature set to 0.1 (low creativity)
- All queries logged for audit

**Status**: ⚠️ Inherent to AI approach

**Monitoring**: Check query logs for anomalies

---

### Technical Debt

#### Code Quality

1. **`chat_interface.py` `run()` method too long** (150+ lines)
   - Should be split into smaller methods
   - Command handlers should be separate functions

2. **Embedded schemas as string literals** (`query/generator.py`)
   - Should be JSON files
   - Easier to maintain and update

3. **No async/await usage**
   - All I/O is synchronous
   - Could improve performance with concurrent operations

#### Testing

1. **No integration tests with real Azure services**
   - All tests use mocks
   - Need separate test environment for end-to-end tests

2. **Query generation not tested**
   - AI calls are mocked (return hardcoded KQL)
   - Need tests with real Azure OpenAI (or recording)

3. **No load/performance tests**
   - Don't know how system behaves under high query volume
   - Need benchmarks for latency and throughput

#### Configuration

1. **No Azure Key Vault integration**
   - Secrets stored in `.env` file (gitignored)
   - Should integrate with Key Vault for production

2. **No configuration validation at startup**
   - Errors discovered when first query runs
   - Should validate on `Settings.load()`

#### Documentation

1. **No API documentation** (not applicable - CLI tool)
2. **No deployment guide for production** (Azure VM, Container Apps, etc.)
3. **No operational playbook** (incident response, monitoring)

---

## Operational Notes

### Monitoring Recommendations

```bash
# Log key metrics
# 1. Query execution time
grep "Query returned" /var/log/pim-audit.log | awk '{print $NF}'

# 2. Query failures
grep "Query failed after" /var/log/pim-audit.log | wc -l

# 3. PIM activations found
grep "Found .* PIM activation" /var/log/pim-audit.log

# 4. AI retry rate
grep "Query failed (attempt" /var/log/pim-audit.log | wc -l
```

### Alerting Suggestions

1. **High query failure rate** (>10%)
   - Indicates AI quality or schema issues
   - Action: Review query logs, update prompts

2. **Unusual PIM activation spike** (>10 in 1 hour)
   - Potential security incident
   - Action: Investigate elevated users

3. **No PIM activations for 24 hours** (if expected)
   - Might indicate data collection issue
   - Action: Verify diagnostic settings enabled

### Backup and Recovery

**What to Back Up**:
- `.env` configuration (if not using Key Vault)
- Custom prompt modifications (if any)
- Query logs (if storing for compliance)

**What NOT to Back Up**:
- Virtual environment (`venv/`)
- Python cache (`__pycache__/`)
- Test artifacts (`.pytest_cache/`, `htmlcov/`)

**Recovery**:
```bash
# Clone repo
git clone <repo-url>

# Restore configuration
cp backup/.env pim-foundry/.env

# Reinstall dependencies
cd pim-foundry
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt

# Verify
pytest tests/ -v
python main.py
```

### Security Best Practices

1. **Never commit `.env` file** (already in `.gitignore`)
2. **Use Managed Identity in production** (not service principals)
3. **Rotate Azure OpenAI keys regularly** (if using key-based auth)
4. **Monitor query logs for suspicious patterns** (injection attempts)
5. **Limit Log Analytics reader permissions** (use custom roles if possible)

### Performance Tuning

```bash
# Adjust query generation temperature (in code)
# src/query/generator.py
temperature=0.1  # Low (consistent, predictable)
temperature=0.3  # Medium (more creative)
temperature=0.5  # High (unpredictable)

# Adjust conversation history size
# src/agent/chat_interface.py
MAX_HISTORY = 3  # Smaller (faster, less context)
MAX_HISTORY = 5  # Default (balanced)
MAX_HISTORY = 10  # Larger (slower, more context)

# Adjust retry attempts
# src/query/executor.py
MAX_RETRIES = 2  # Faster failure
MAX_RETRIES = 3  # Default (balanced)
MAX_RETRIES = 5  # More resilient (slower)
```

---

## Quick Reference Card

### Essential Commands

```bash
# Setup
python -m venv venv && source venv/bin/activate && pip install -r requirements.txt

# Run
python main.py

# Test
pytest tests/ -v

# Debug
LOG_LEVEL=DEBUG python main.py

# Batch report
python main.py --mode batch > report-$(date +%Y%m%d).md
```

### Emergency Troubleshooting

```bash
# 1. Check auth
az account show

# 2. Check config
cat .env

# 3. Check venv
which python

# 4. Check logs
grep ERROR /var/log/pim-audit.log | tail -20

# 5. Fresh start
deactivate && rm -rf venv && python -m venv venv && source venv/bin/activate && pip install -r requirements.txt
```

---

**Document Owner**: Development Team  
**Last Updated**: February 6, 2026  
**Support**: [Create issue on GitHub] | [Team Slack: #pim-foundry]
