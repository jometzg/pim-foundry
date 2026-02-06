# Helper script to get Log Analytics query credentials for REST Client
# Run this script to get the values needed for log_analytics_query.http

Write-Host "=== Azure Log Analytics REST API Credentials ===" -ForegroundColor Cyan
Write-Host ""

# Get workspace ID from .env
$envFile = ".env"
if (Test-Path $envFile) {
    $workspaceId = Get-Content $envFile | Where-Object { $_ -match '^LOG_ANALYTICS_WORKSPACE_ID=' } | ForEach-Object { $_.Split('=')[1].Trim() }
    if ($workspaceId) {
        Write-Host "Workspace ID (from .env):" -ForegroundColor Green
        Write-Host $workspaceId
        Write-Host ""
    }
} else {
    Write-Host "No .env file found. Get workspace ID from Azure Portal." -ForegroundColor Yellow
    Write-Host ""
}

# Get access token
Write-Host "Getting access token..." -ForegroundColor Yellow
try {
    $token = az account get-access-token --resource https://api.loganalytics.io --query accessToken -o tsv
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "Access Token:" -ForegroundColor Green
        Write-Host $token
        Write-Host ""
        Write-Host "Token expires in ~1 hour" -ForegroundColor Yellow
        Write-Host ""
        
        # Copy to clipboard if available
        try {
            $token | Set-Clipboard
            Write-Host "✓ Token copied to clipboard!" -ForegroundColor Green
        } catch {
            Write-Host "Note: Could not copy to clipboard" -ForegroundColor Yellow
        }
    } else {
        Write-Host "Failed to get access token. Make sure you're logged in with 'az login'" -ForegroundColor Red
    }
} catch {
    Write-Host "Error: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "Make sure Azure CLI is installed and you're logged in (az login)" -ForegroundColor Yellow
}

Write-Host ""
Write-Host "=== Next Steps ===" -ForegroundColor Cyan
Write-Host "1. Open log_analytics_query.http in VS Code"
Write-Host "2. Replace @workspaceId with the Workspace ID above"
Write-Host "3. Replace @accessToken with the Access Token above (or it's in clipboard)"
Write-Host "4. Click 'Send Request' above any ### separator"
Write-Host ""
