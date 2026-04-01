================================================================================
 LifeRhythm — Lifestyle Stability App
 Installation & Setup Guide
================================================================================

OVERVIEW
--------
LifeRhythm is a cloud application that analyses your daily routine across six
dimensions: sleep, meals, exercise, screen time, grocery habits, and health
activity. It integrates six web services to return a Routine Stability Index
(RSI) score from 0-100 with personalised alerts and recommendations.

Deployed on AWS (Lambda + API Gateway + S3).

--------------------------------------------------------------------------------
REQUIREMENTS
--------------------------------------------------------------------------------

Make sure you have the following installed before running locally:

  - Python 3.11 or higher       https://www.python.org/downloads/
  - pip (comes with Python)
  - A modern web browser (Chrome, Firefox, Edge)
  - Git (optional, for cloning)  https://git-scm.com/

--------------------------------------------------------------------------------
PROJECT FILES
--------------------------------------------------------------------------------

  main.py                  FastAPI backend + AWS Lambda handler
  app.py                   Original Flask version (not used in deployment)
  serve.py                 Local development server launcher
  frontend.html            Single-page frontend application
  requirements.txt         Python dependencies
  Dockerfile               Container config (for Cloud Run alternative)
  cloudbuild.yaml          GCP Cloud Run deployment config (alternative)
  postman_collection.json  Postman API test collection (import to test)
  lambda_function.zip      Pre-packaged zip for AWS Lambda upload
  README.md                Project overview
  README.txt               This file

--------------------------------------------------------------------------------
OPTION 1 — RUN LOCALLY (Development)
--------------------------------------------------------------------------------

Step 1: Clone or extract the project

  If cloning from Git:
    git clone https://github.com/yourusername/LifestyleApp.git
    cd LifestyleApp

  If using the zip file:
    Extract LifestyleApp.zip and open the folder in VS Code

Step 2: Install Python dependencies

  Open a terminal (PowerShell or Command Prompt) inside the project folder
  and run:

    pip install -r requirements.txt

  If you get a permission error, try:

    pip install -r requirements.txt --user

Step 3: Start the application

  Run the following command to start both the API and the frontend server:

    python serve.py

  This will:
    - Start the FastAPI backend on  http://localhost:8000
    - Start the frontend server on  http://localhost:3000
    - Automatically open your browser

Step 4: Open the app

  If the browser does not open automatically, go to:

    http://localhost:3000/frontend.html

  IMPORTANT: Do NOT open frontend.html by double-clicking it.
  It must be served over HTTP (localhost), not file://.
  Opening via file:// will cause all API calls to fail.

Step 5: Test the API separately (optional)

  To run just the FastAPI backend:

    uvicorn main:app --reload --port 8000

  Then open Swagger docs at:

    http://localhost:8000/docs

  Or import postman_collection.json into Postman to test all endpoints.

--------------------------------------------------------------------------------
OPTION 2 — DEPLOYED VERSION (AWS)
--------------------------------------------------------------------------------

The application is already deployed and accessible at:

  Frontend (S3):
    http://liferhythm-app-2026.s3-website-us-east-1.amazonaws.com

  Backend API (Lambda + API Gateway):
    https://2u736o5k8k.execute-api.us-east-1.amazonaws.com/prod

  Health check (confirm API is running):
    https://2u736o5k8k.execute-api.us-east-1.amazonaws.com/prod/api/health

No installation needed to use the deployed version — just open the S3 URL
in any browser.

--------------------------------------------------------------------------------
OPTION 3 — DEPLOY TO AWS YOURSELF (AWS Learner Lab)
--------------------------------------------------------------------------------

If you want to deploy your own instance:

Step 1: Package dependencies for AWS Lambda (Linux-compatible)

  Run in PowerShell from the project folder:

    pip install fastapi mangum pydantic -t ./package --platform mlinux_x86_64 --implementation cp --python-version 3.11 --only-binary=:all:

    Copy-Item main.py ./package/

    cd package
    Compress-Archive -Path * -DestinationPath ../lambda_function.zip -Force
    cd ..

Step 2: Create Lambda function

  - Go to AWS Console > Lambda > Create Function
  - Runtime: Python 3.11
  - Upload lambda_function.zip
  - Set handler to: main.handler
  - Memory: 256 MB, Timeout: 30 seconds
  - Execution role: LabRole (for Learner Lab)

Step 3: Create API Gateway

  - Go to API Gateway > Create API > REST API
  - Create resource /api with sub-resources:
      /stability  (POST)
      /sleep      (POST)
      /meals      (POST)
      /exercise   (POST)
      /health     (GET)
  - Each method: Lambda Proxy Integration > routine-stability-api
  - Enable CORS on all resources
  - Deploy to stage: prod
  - Copy the Invoke URL

Step 4: Update frontend.html

  Open frontend.html in VS Code and find this block:

    const API_BASE = (() => {
      const host = window.location.hostname;
      if (!host || host === 'localhost' || host === '127.0.0.1') {
        return 'http://localhost:8000';
      }
      return 'https://YOUR-CLOUD-RUN-URL.a.run.app';  // <-- change this
    })();

  Replace the last return line with your API Gateway Invoke URL:

    return 'https://XXXXXXXXXX.execute-api.us-east-1.amazonaws.com/prod';

  Save the file.

Step 5: Host frontend on S3

  - Create S3 bucket (uncheck Block all public access)
  - Upload frontend.html
  - Enable Static website hosting (index: frontend.html)
  - Add bucket policy:

    {
      "Version": "2012-10-17",
      "Statement": [{
        "Sid": "PublicReadGetObject",
        "Effect": "Allow",
        "Principal": "*",
        "Action": "s3:GetObject",
        "Resource": "arn:aws:s3:::YOUR-BUCKET-NAME/*"
      }]
    }

  - Access your app at the S3 website endpoint URL

--------------------------------------------------------------------------------
API ENDPOINTS
--------------------------------------------------------------------------------

  GET  /api/health       Health check
  POST /api/stability    Full RSI analysis (main endpoint)
  POST /api/sleep        Sleep score only
  POST /api/meals        Meal regularity score only
  POST /api/exercise     Exercise score only

Example request (POST /api/stability):

  {
    "user_id": "test-user",
    "sleep": {
      "sleep_times": ["23:00", "23:15", "23:00", "23:30", "23:00"],
      "wake_times":  ["07:00", "07:10", "07:00", "07:15", "07:00"]
    },
    "meals": [
      { "breakfast": "08:00", "lunch": "13:00", "dinner": "19:00" },
      { "breakfast": "08:15", "lunch": "13:10", "dinner": "19:15" }
    ],
    "exercise": {
      "frequency_per_week": 4,
      "duration_minutes": 45,
      "types": ["running", "yoga", "cycling"]
    }
  }

All times must be in 24-hour HH:MM format (e.g. 23:30 not 11:30pm).

--------------------------------------------------------------------------------
INTEGRATED WEB SERVICES
--------------------------------------------------------------------------------

  1. Routine Stability Index API  (self-authored)
     POST https://2u736o5k8k.execute-api.us-east-1.amazonaws.com/prod/api/stability

  2. ScreenSense API  (classmate)
     POST http://Screensense-api-env.eba-axpayxy8.us-east-1.elasticbeanstalk.com/api/v1/analysis/usage

  3. Food Prediction API  (classmate)
     POST http://food-api-env.eba-bh3rshef.us-east-1.elasticbeanstalk.com/predict

  4. Health Activity API  (classmate)
     POST http://13.60.233.151:5000/api/health

  5. Open-Meteo Weather  (public)
     GET  https://api.open-meteo.com/v1/forecast

  6. Open-Meteo UV Index  (public)
     GET  https://api.open-meteo.com/v1/forecast?hourly=uv_index

--------------------------------------------------------------------------------
TESTING WITH POSTMAN
--------------------------------------------------------------------------------

  1. Open Postman
  2. Click File > Import > Upload Files
  3. Select postman_collection.json from the project folder
  4. 8 pre-built requests will appear covering all endpoints
  5. Set the baseUrl variable to:
       - http://localhost:8000  (for local testing)
       - https://2u736o5k8k.execute-api.us-east-1.amazonaws.com/prod  (deployed)

--------------------------------------------------------------------------------
TROUBLESHOOTING
--------------------------------------------------------------------------------

  Problem: "NetworkError when attempting to fetch resource"
  Fix: You are opening frontend.html directly (file://). Use python serve.py
       and open http://localhost:3000/frontend.html instead.

  Problem: "Cannot access 'API_BASE' before initialization"
  Fix: Hard refresh the browser with Ctrl + Shift + R

  Problem: Lambda returns "No module named pydantic_core"
  Fix: Repackage using --platform mlinux_x86_64 flag (see Step 1 above)

  Problem: S3 bucket shows "NoSuchBucket"
  Fix: Learner Lab sessions reset resources. Recreate the bucket and
       re-upload frontend.html.

  Problem: API Gateway returns "Missing Authentication Token"
  Fix: This is normal for the base URL. Test with /api/health appended.

--------------------------------------------------------------------------------
NOTES
--------------------------------------------------------------------------------

  - AWS Learner Lab sessions expire after a few hours. Lambda and API Gateway
    persist but S3 buckets may be deleted on session reset.
  - Classmate APIs are external services. If they are unavailable, the app
    falls back to locally computed scores automatically.
  - CORS is open on the backend (Access-Control-Allow-Origin: *) so the
    frontend can call the API from any host.

--------------------------------------------------------------------------------
 Module: Cloud Application Development | National College of Ireland | 2025
================================================================================
