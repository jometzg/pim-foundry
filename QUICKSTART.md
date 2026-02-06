# Quick Start Guide

Get up and running with the Azure PIM Activity Audit Agent in 5 minutes.

## Prerequisites

- Python 3.11 or higher
- Azure subscription with:
  - Azure OpenAI service (GPT-4 deployment)
  - Log Analytics workspace
- Azure CLI installed and configured

## Step 1: Verify Azure Resources

```powershell
# Login to Azure
az login

# Verify you have access to OpenAI
az cognitiveservices account list --query "[?kind=='OpenAI']"

# Verify you have access to Log Analytics
az monitor log-analytics workspace list
```

## Step 2: Get Resource Information

```powershell
# Get OpenAI endpoint
az cognitiveservices account show `
  --name YOUR_OPENAI_NAME `
  --resource-group YOUR_RG `
  --query "properties.endpoint" -o tsv

# Get Log Analytics workspace ID
az monitor log-analytics workspace show `
  --workspace-name YOUR_WORKSPACE_NAME `
  --resource-group YOUR_RG `
  --query "customerId" -o tsv
```

## Step 3: Verify RBAC Permissions

You need these roles assigned:

**On Azure OpenAI Resource:**
```powershell
az role assignment create `
  --role "Cognitive Services OpenAI User" `
  --assignee $(az ad signed-in-user show --query id -o tsv) `
  --scope /subscriptions/YOUR_SUB/resourceGroups/YOUR_RG/providers/Microsoft.CognitiveServices/accounts/YOUR_OPENAI
```

**On Log Analytics Workspace:**
```powershell
az role assignment create `
  --role "Log Analytics Reader" `
  --assignee $(az ad signed-in-user show --query id -o tsv) `
  --scope /subscriptions/YOUR_SUB/resourceGroups/YOUR_RG/providers/Microsoft.OperationalInsights/workspaces/YOUR_WORKSPACE
```

## Step 4: Configure Environment

```powershell
# Navigate to project directory
cd c:\dev\sre-agent\pim-foundry

# Activate virtual environment
.\venv\Scripts\activate

# Copy and edit configuration
copy .env.template .env
notepad .env
```

Edit `.env` with your values:
```env
AZURE_OPENAI_ENDPOINT=https://your-openai.openai.azure.com/
LOG_ANALYTICS_WORKSPACE_ID=12345678-1234-1234-1234-123456789012
AZURE_OPENAI_DEPLOYMENT=gpt-4
LOG_LEVEL=INFO
```

## Step 5: Test Configuration

```powershell
# Run quick test (will validate connectivity)
python -c "from config.settings import Settings; s = Settings.load(); print('✓ Configuration loaded')"
```

## Step 6: Run the Agent

### Interactive Mode (Default)
```powershell
python main.py
```

Try these commands:
- `scan` - Scan for PIM activations in last 24 hours
- `What did user@domain.com do?` - Query specific user activities
- `help` - Show available commands
- `exit` - Exit the agent

### Batch Mode (Automated)
```powershell
python main.py --mode batch
```

Output will show all PIM activations and activities in a markdown report.

## Troubleshooting

### Error: "AZURE_OPENAI_ENDPOINT environment variable is required"
- Ensure `.env` file exists in project root
- Check that `.env` has correct variable names

### Error: "Failed to authenticate to Azure OpenAI"
- Verify you're logged in: `az login`
- Check RBAC: `az role assignment list --assignee $(az ad signed-in-user show --query id -o tsv) --scope YOUR_OPENAI_SCOPE`
- Ensure OpenAI endpoint URL is correct (must start with https://)

### Error: "Failed to authenticate to Log Analytics"
- Verify you're logged in: `az login`
- Check RBAC: `az role assignment list --assignee $(az ad signed-in-user show --query id -o tsv) --scope YOUR_WORKSPACE_SCOPE`
- Ensure workspace ID is correct GUID format

### No PIM activations found
- Verify PIM is enabled in your Azure AD
- Check that PIM events are being logged to Log Analytics
- Try extending lookback period (currently 24 hours)

### Query generation failures
- Ensure GPT-4 deployment name matches your Azure OpenAI deployment
- Check Azure OpenAI quota and limits
- Review logs for detailed error messages (set LOG_LEVEL=DEBUG)

## Testing

Run the test suite to verify everything works:

```powershell
# Run all tests
pytest tests/ -v

# Run with coverage report
pytest tests/ --cov=src --cov-report=html

# Open coverage report
start htmlcov\index.html
```

## Example Session

```
PS C:\dev\sre-agent\pim-foundry> python main.py
================================================================================
🤖  Azure PIM Activity Audit Agent - Interactive Mode
================================================================================

Commands:
  scan  - Scan for PIM activations in last 24 hours
  exit  - Exit the agent
  help  - Show this help message

You can also ask questions in natural language, such as:
  - What did john.doe@contoso.com do?
  - Show me failed operations in the last hour
  - What did they do? (referring to last mentioned user)

Validating Azure connectivity...
✓ Azure authentication successful
✓ Azure OpenAI connectivity verified
✓ Log Analytics connectivity verified
✅ All Azure services validated successfully

> scan

📊 Scanning for PIM activations (last 24 hours)...

Found 2 elevated user(s):

1. **john.doe@contoso.com** (activated 2.5h ago)
2. **jane.smith@contoso.com** (activated 5.2h ago)

You can ask about specific users, e.g.:
  > What did john.doe@contoso.com do?

> What did john.doe@contoso.com do?

🔎 Looking up activities for john.doe@contoso.com...

📋 **Activities for john.doe@contoso.com**

*Total: 2 activities*

- [2026-02-05 10:30:15] Create or Update Web App on /subscriptions/.../Microsoft.Web/sites/app-prod (Success)
- [2026-02-05 10:45:22] Update Network Security Group on /subscriptions/.../Microsoft.Network/networkSecurityGroups/nsg-prod (Success)

> exit

👋 Goodbye!
```

## Next Steps

- **Automate**: Schedule batch mode runs with Windows Task Scheduler or Azure DevOps pipelines
- **Monitor**: Integrate with your alerting system (parse batch mode output)
- **Customize**: Modify query schemas in `src/query/generator.py` for your environment
- **Extend**: Add new commands to chat interface in `src/agent/chat_interface.py`

## Support

For issues or questions:
1. Check the [README.md](README.md) for detailed documentation
2. Review [IMPLEMENTATION_SUMMARY.md](IMPLEMENTATION_SUMMARY.md) for technical details
3. Enable DEBUG logging: Set `LOG_LEVEL=DEBUG` in `.env`
4. Check application logs for detailed error messages

---

**Ready to monitor PIM activations!** 🚀
