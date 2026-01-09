# Vertex AI Setup Guide - Claude 3.5 Sonnet for Comic Grading

This guide walks you through setting up Google Cloud Vertex AI with Claude 3.5 Sonnet for real comic book vision analysis.

## Prerequisites

- Google Cloud account
- Google Cloud Project (or create a new one)
- Billing enabled on your project

## Step 1: Enable Required APIs

1. Go to the [Google Cloud Console](https://console.cloud.google.com/)
2. Select your project (or create a new one)
3. Enable the following APIs:
   - **Vertex AI API**: https://console.cloud.google.com/apis/library/aiplatform.googleapis.com
   - **Cloud Resource Manager API**: https://console.cloud.google.com/apis/library/cloudresourcemanager.googleapis.com

## Step 2: Enable Claude 3.5 Sonnet in Model Garden

1. Go to **Vertex AI** → **Model Garden**
2. Search for "**Claude 3.5 Sonnet**"
3. Click **Enable** to add it to your project
4. Accept any terms of service if prompted

**Note**: Claude 3.5 Sonnet is available in Vertex AI Model Garden. The model ID is: `claude-3-5-sonnet@20241022`

## Step 3: Create a Service Account

1. Go to **IAM & Admin** → **Service Accounts**
   - URL: https://console.cloud.google.com/iam-admin/serviceaccounts
2. Click **Create Service Account**
3. Enter details:
   - **Name**: `comic-agent-service-account`
   - **Description**: `Service account for comic book grading agent`
4. Click **Create and Continue**

## Step 4: Grant Permissions

Grant the following roles to your service account:

- **Vertex AI User** (`roles/aiplatform.user`)
  - Allows calling Vertex AI models

Optional (if storing images in Cloud Storage):
- **Storage Object Viewer** (`roles/storage.objectViewer`)

Click **Continue** → **Done**

## Step 5: Create and Download Service Account Key

1. Find your service account in the list
2. Click the **three-dot menu** → **Manage keys**
3. Click **Add Key** → **Create new key**
4. Choose **JSON** format
5. Click **Create**
6. A JSON file will download - **Save this securely!**

**⚠️ IMPORTANT**: This JSON file contains credentials. Never commit it to git!

## Step 6: Configure Your Project

### 6.1 Move the JSON key file

```bash
# Move the downloaded JSON file to your project directory
mv ~/Downloads/your-project-xxxxx.json ~/Desktop/james-agents-main/service-account-key.json
```

### 6.2 Update .env file

Open `/Users/salgado/Desktop/james-agents-main/.env` and update:

```env
# Path to your service account JSON file
GOOGLE_APPLICATION_CREDENTIALS="/Users/salgado/Desktop/james-agents-main/service-account-key.json"

# Your Google Cloud Project ID (find it in the Cloud Console)
GOOGLE_CLOUD_PROJECT="your-project-id"

# Region (Claude is available in us-central1)
GOOGLE_CLOUD_LOCATION="us-central1"
```

**To find your Project ID**:
1. Go to [Cloud Console](https://console.cloud.google.com/)
2. Click the project dropdown at the top
3. Your Project ID is shown next to the project name

### 6.3 Add to .gitignore

Ensure your `.gitignore` includes:

```
service-account-key.json
*.json
.env
```

## Step 7: Install Dependencies

```bash
cd /Users/salgado/Desktop/james-agents-main
source venv/bin/activate
pip install -r requirements.txt
```

This will install:
- `google-cloud-aiplatform` - Vertex AI SDK
- All other required dependencies

## Step 8: Test the Setup

Run a quick test:

```bash
python3 -c "
import os
from dotenv import load_dotenv
load_dotenv()

print('✓ GOOGLE_APPLICATION_CREDENTIALS:', os.getenv('GOOGLE_APPLICATION_CREDENTIALS'))
print('✓ GOOGLE_CLOUD_PROJECT:', os.getenv('GOOGLE_CLOUD_PROJECT'))
print('✓ GOOGLE_CLOUD_LOCATION:', os.getenv('GOOGLE_CLOUD_LOCATION'))

import vertexai
vertexai.init(project=os.getenv('GOOGLE_CLOUD_PROJECT'), location=os.getenv('GOOGLE_CLOUD_LOCATION'))
print('✓ Vertex AI initialized successfully!')
"
```

If successful, you should see:
```
✓ GOOGLE_APPLICATION_CREDENTIALS: /Users/salgado/Desktop/james-agents-main/service-account-key.json
✓ GOOGLE_CLOUD_PROJECT: your-project-id
✓ GOOGLE_CLOUD_LOCATION: us-central1
✓ Vertex AI initialized successfully!
```

## Step 9: Run the Comic Grading Workflow

```bash
python3 run_workflow.py
```

You should now see:
```
✅ Claude 3.5 Sonnet via Vertex AI initialized (project: your-project-id)
```

Instead of:
```
📝 Using mock vision data
```

## Pricing Information

**Claude 3.5 Sonnet via Vertex AI**:
- Input: ~$3.00 per million tokens
- Output: ~$15.00 per million tokens
- Images: Each image counts as tokens based on size

**Estimated cost for your 3,093 comics**:
- ~$9-12 total for full collection analysis
- ~$0.003 per comic

## Troubleshooting

### Error: "Permission denied"
- Ensure your service account has **Vertex AI User** role
- Check that billing is enabled on your project

### Error: "Model not found"
- Ensure Claude 3.5 Sonnet is enabled in Model Garden
- Check that you're using the correct region (`us-central1`)

### Error: "Could not automatically determine credentials"
- Check that `GOOGLE_APPLICATION_CREDENTIALS` points to the correct JSON file
- Ensure the path is absolute, not relative

### Still using mock data?
- Verify all three environment variables are set:
  - `GOOGLE_APPLICATION_CREDENTIALS`
  - `GOOGLE_CLOUD_PROJECT`
  - `GOOGLE_CLOUD_LOCATION`
- Restart your terminal/Python session after updating `.env`

## Security Best Practices

1. **Never commit** service account JSON files to git
2. **Rotate keys** periodically (every 90 days recommended)
3. **Use least privilege**: Only grant necessary permissions
4. **Monitor usage**: Check Cloud Console for unexpected API calls
5. **Delete unused keys**: Remove old service account keys

## What Happens Now

With Claude 3.5 Sonnet enabled, the system will:

1. ✅ Analyze each comic image with real computer vision
2. ✅ Identify series title and issue number from the cover
3. ✅ Detect actual physical defects (creases, spine wear, corner damage)
4. ✅ Provide condition confidence scores
5. ✅ Generate accurate CGC grade estimates
6. ✅ Calculate real ROI based on detected condition

No more mock data - real analysis of your 3,093 comics!

## Next Steps

Once Vertex AI is configured:
1. Test with a few sample comics first
2. Review the accuracy of the defect detection
3. Adjust grading thresholds if needed
4. Run the full collection analysis

---

**Need help?** Check the [Vertex AI documentation](https://cloud.google.com/vertex-ai/docs) or [Claude API docs](https://docs.anthropic.com/claude/docs).
