import csv
import os
import pandas as pd
from datetime import datetime

# Create a new timestamped filename each time the module is imported
current_time = datetime.now().strftime("%Y%m%d_%H%M%S")
csv_filename = f"responses_{current_time}.csv"

# Define path for CSV file
RESPONSES_CSV_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), csv_filename)

# Ensure we always use absolute path
RESPONSES_CSV_FILE = os.path.abspath(RESPONSES_CSV_FILE)

# Print info about the new file being created
print(f"Creating new conversation file for this session: {csv_filename}")

def save_response_to_csv(query, response, is_hand_raised=False):
    """
    Save a query and response to a CSV file with timestamp
    
    Args:
        query: User's question
        response: AI's response
        is_hand_raised: Flag indicating if this is from a hand raise event
    """
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    
    try:
        print(f"Saving response to: {RESPONSES_CSV_FILE}")
        
        # Create file with headers if it doesn't exist
        file_exists = os.path.isfile(RESPONSES_CSV_FILE)
        
        if file_exists:
            print(f"CSV file exists, appending data")
        else:
            print(f"CSV file does not exist, creating new file")
            
            # Make sure the directory exists
            os.makedirs(os.path.dirname(RESPONSES_CSV_FILE), exist_ok=True)
        
        with open(RESPONSES_CSV_FILE, mode='a', newline='', encoding='utf-8') as file:
            writer = csv.writer(file)
            
            # Write headers if file is new
            if not file_exists:
                writer.writerow(['Timestamp', 'Query', 'Response', 'HandRaised'])
            
            # Ensure query and response are strings
            query_str = str(query) if query is not None else ""
            response_str = str(response) if response is not None else ""
            
            # Write data
            writer.writerow([timestamp, query_str, response_str, is_hand_raised])
        
        print(f"Response saved to CSV at {timestamp}")
        return True
    except Exception as e:
        print(f"Error saving response to CSV: {str(e)}")
        return False

def get_previous_responses(limit=5):
    """
    Retrieve previous responses from the CSV file
    
    Args:
        limit: Maximum number of previous responses to retrieve
        
    Returns:
        List of dictionaries containing previous responses
    """
    if not os.path.isfile(RESPONSES_CSV_FILE):
        return []
    
    try:
        # Read the CSV file into a pandas DataFrame
        df = pd.read_csv(RESPONSES_CSV_FILE)
        
        # Sort by timestamp, newest first
        df = df.sort_values(by='Timestamp', ascending=False)
        
        # Get the most recent entries
        recent_responses = df.head(limit).to_dict('records')
        return recent_responses
    except Exception as e:
        print(f"Error reading responses CSV: {str(e)}")
        return []

def get_response_context():
    """
    Get context from previous responses to enhance AI responses
    
    Returns:
        String containing formatted conversation history
    """
    previous = get_previous_responses(limit=5)
    
    if not previous:
        return ""
    
    # Format history for the model
    context = "Previous conversation history:\n\n"
    
    for entry in reversed(previous):  # Oldest to newest
        context += f"User: {entry['Query']}\n"
        context += f"AI: {entry['Response']}\n\n"
        
    return context