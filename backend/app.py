"""
QuickSight Dashboard Embedding Demo - Backend Server
Simple Flask application to generate embed URLs for registered users
"""

from flask import Flask, jsonify, send_from_directory
from flask_cors import CORS
import boto3
from botocore.exceptions import ClientError
import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
# override=True ensures .env values take precedence over shell environment
env_path = Path(__file__).parent.parent / '.env'
load_dotenv(dotenv_path=env_path, override=True)

app = Flask(__name__, static_folder='../frontend')
CORS(app)

# Configuration - Loaded from .env file
AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')
AWS_ACCOUNT_ID = os.environ.get('AWS_ACCOUNT_ID', 'YOUR_ACCOUNT_ID')
QUICKSIGHT_NAMESPACE = os.environ.get('QUICKSIGHT_NAMESPACE', 'default')
DASHBOARD_ID = os.environ.get('DASHBOARD_ID', 'YOUR_DASHBOARD_ID')
QUICKSIGHT_CHATAGENT_ARN = os.environ.get('QUICKSIGHT_CHATAGENT_ARN', 'QUICKSIGHT_CHATAGENT_ARN')

# Parse allowed domains - strip whitespace and filter empty strings
allowed_domains_str = os.environ.get('ALLOWED_DOMAINS', 'http://localhost:5000')
ALLOWED_DOMAINS = [d.strip() for d in allowed_domains_str.split(',') if d.strip()]

# Initialize QuickSight client
quicksight_client = boto3.client('quicksight', region_name=AWS_REGION)


@app.route('/')
def index():
    """Serve the frontend HTML page"""
    return send_from_directory('../frontend', 'index.html')


@app.route('/api/user-info', methods=['GET'])
def get_user_info():
    """
    Return the current QuickSight user information
    """
    user_arn = os.environ.get('QUICKSIGHT_USER_ARN', '')
    
    # Extract username from ARN
    # Format: arn:aws:quicksight:region:account:user/namespace/username
    username = 'Guest'
    if user_arn:
        try:
            # Split by '/' and get the last part
            parts = user_arn.split('/')
            if len(parts) >= 3:
                username = parts[-1]  # Get the username part
        except Exception:
            username = 'Unknown'
    
    return jsonify({
        'success': True,
        'username': username,
        'userArn': user_arn
    })


@app.route('/api/embed-url', methods=['GET'])
def get_embed_url():
    """
    Generate and return QuickSight embed URL
    Tries registered user embedding first (no session capacity needed),
    falls back to anonymous if configured
    """
    # Get embedding mode from environment (default to registered)
    embedding_mode = os.environ.get('EMBEDDING_MODE', 'registered')
    user_arn = os.environ.get('QUICKSIGHT_USER_ARN', '')
    
    try:
        if embedding_mode == 'registered' and user_arn:
            # Use registered user embedding (no session capacity required)
            # Note: AllowedDomains is optional for registered users
            

            dashboard_response = quicksight_client.generate_embed_url_for_registered_user(
                AwsAccountId=AWS_ACCOUNT_ID,
                UserArn=user_arn,
                ExperienceConfiguration={
                    'Dashboard': {
                        'InitialDashboardId': DASHBOARD_ID,
                    }
                },
                SessionLifetimeInMinutes=600
            )

            chat_response = quicksight_client.generate_embed_url_for_registered_user(
                AwsAccountId=AWS_ACCOUNT_ID,
                UserArn=user_arn,
                ExperienceConfiguration={
                    'QuickChat': {}
                },
                SessionLifetimeInMinutes=600
            )
        else:
            # Use anonymous user embedding (requires session capacity)
            dashboard_arn = f"arn:aws:quicksight:{AWS_REGION}:{AWS_ACCOUNT_ID}:dashboard/{DASHBOARD_ID}"
            
            dashboard_response = quicksight_client.generate_embed_url_for_anonymous_user(
                AwsAccountId=AWS_ACCOUNT_ID,
                Namespace=QUICKSIGHT_NAMESPACE,
                AuthorizedResourceArns=[dashboard_arn],
                AllowedDomains=ALLOWED_DOMAINS,
                ExperienceConfiguration={
                    'Dashboard': {
                        'InitialDashboardId': DASHBOARD_ID
                    }
                },
                SessionLifetimeInMinutes=600
            )
        
        return jsonify({
            'success': True,
            'dashboard_embedUrl': dashboard_response['EmbedUrl'],
            'chat_embedUrl': chat_response['EmbedUrl'],
            'requestId': dashboard_response['RequestId'],
            'mode': embedding_mode
        })
        
    except ClientError as e:
        error_code = e.response['Error']['Code']
        error_message = e.response['Error']['Message']
        
        # Provide helpful error messages
        if 'Capacity Pricing' in error_message:
            error_message += " Try using registered user embedding instead (set EMBEDDING_MODE=registered and QUICKSIGHT_USER_ARN in .env)"
        
        return jsonify({
            'success': False,
            'error': error_code,
            'message': error_message
        }), 500
        
    except Exception as e:
        return jsonify({
            'success': False,
            'error': 'UnknownError',
            'message': str(e)
        }), 500


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({'status': 'healthy'})


if __name__ == '__main__':
    embedding_mode = os.environ.get('EMBEDDING_MODE', 'registered')
    user_arn = os.environ.get('QUICKSIGHT_USER_ARN', 'NOT_SET')
    
    print("=" * 80)
    print("QuickSight Embedding Demo Server")
    print("=" * 80)
    print(f"✓ Loaded configuration from: {env_path}")
    print(f"\nConfiguration:")
    print(f"  AWS Region: {AWS_REGION}")
    print(f"  AWS Account ID: {AWS_ACCOUNT_ID}")
    print(f"  Dashboard ID: {DASHBOARD_ID}")
    print(f"  Embedding Mode: {embedding_mode}")
    if embedding_mode == 'registered':
        print(f"  User ARN: {user_arn}")
    print(f"  Allowed Domains: {ALLOWED_DOMAINS}")
    print("=" * 80)
    
    # Validation warnings
    if AWS_ACCOUNT_ID == 'YOUR_ACCOUNT_ID':
        print("\n⚠️  WARNING: AWS_ACCOUNT_ID not set in .env file!")
    if DASHBOARD_ID == 'YOUR_DASHBOARD_ID':
        print("⚠️  WARNING: DASHBOARD_ID not set in .env file!")
    if user_arn == 'NOT_SET' or 'YOUR_USERNAME' in user_arn:
        print("⚠️  WARNING: QUICKSIGHT_USER_ARN not set properly in .env file!")
    
    print("\n🚀 Starting server on http://localhost:5000")
    print("   Open your browser and navigate to http://localhost:5000\n")
    
    app.run(debug=True, host='0.0.0.0', port=5000)
