import requests

def send_user_record_to_sheets(record: dict, webhook_url: str):
    try:
        if not webhook_url:
            return False, "No webhook URL configured"
        
        response = requests.post(webhook_url, json=record, timeout=10)
        
        if response.status_code == 200:
            return True, "Sent to Google Sheets successfully"
        else:
            return False, f"Sheets webhook failed: {response.status_code}"
    except Exception as e:
        return False, f"Sheets error: {str(e)}"
