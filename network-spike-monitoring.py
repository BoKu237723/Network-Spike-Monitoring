from datetime import datetime
import time
import logging
from collections import deque
import psutil
import statistics
import mysql.connector
from mysql.connector import Error
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart

# Configure logging
logging.basicConfig(
    filename='network_monitor.log',
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

# Constants
DATA_RATE_THRESHOLD = 10 * 1024  # 10 KB/s
SPIKE_MULTIPLIER = 2.0
HISTORY_SIZE = 10
CHECK_INTERVAL = 10  # seconds

# Database configuration
DB_CONFIG = {
    'host': 'localhost',
    'database': '001_network_monitor',
    'user': 'root',
    'password': 'root'
}

# Email configuration
EMAIL_CONFIG = {
    'smtp_server': 'smtp.gmail.com',
    'smtp_port': 587,
    'sender_email': 'sender1@gmail.com',
    'sender_password': 'pass',
    'receiver_email': ['receiver1@gmail.com', 'receiver2@gmail.com']
}

class DatabaseManager:
    def __init__(self, config):
        self.config = config
        self.create_connection()
        self.create_tables()
        
    def create_connection(self):
        try:
            self.connection = mysql.connector.connect(**self.config)
            if self.connection.is_connected():
                logging.info("Connected to MySQL database")
        except Error as e:
            logging.error(f"Error connecting to MySQL: {e}")
            self.connection = None
            
    def create_tables(self):
        if self.connection is None:
            return
            
        try:
            cursor = self.connection.cursor()
            
            # Create network_usage table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS network_usage (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    timestamp DATETIME,
                    sent_rate FLOAT,
                    recv_rate FLOAT,
                    total_rate FLOAT,
                    is_high_usage BOOLEAN,
                    is_spike BOOLEAN
                )
            """)
            
            # Create alerts table
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS alerts (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    timestamp DATETIME,
                    alert_type VARCHAR(50),
                    message TEXT,
                    sent_rate FLOAT,
                    recv_rate FLOAT,
                    total_rate FLOAT
                )
            """)
            
            self.connection.commit()
            cursor.close()
            logging.info("Database tables created or already exist")
            
        except Error as e:
            logging.error(f"Error creating tables: {e}")
            
    def insert_network_usage(self, timestamp, sent_rate, recv_rate, total_rate, is_high_usage, is_spike):
        if self.connection is None:
            return
            
        try:
            cursor = self.connection.cursor()
            query = """
                INSERT INTO network_usage (timestamp, sent_rate, recv_rate, total_rate, is_high_usage, is_spike)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            cursor.execute(query, (timestamp, sent_rate, recv_rate, total_rate, is_high_usage, is_spike))
            self.connection.commit()
            cursor.close()
        except Error as e:
            logging.error(f"Error inserting network usage: {e}")
            # Try to reconnect if connection is lost
            if not self.connection.is_connected():
                self.create_connection()
                
    def insert_alert(self, timestamp, alert_type, message, sent_rate, recv_rate, total_rate):
        if self.connection is None:
            return
            
        try:
            cursor = self.connection.cursor()
            query = """
                INSERT INTO alerts (timestamp, alert_type, message, sent_rate, recv_rate, total_rate)
                VALUES (%s, %s, %s, %s, %s, %s)
            """
            cursor.execute(query, (timestamp, alert_type, message, sent_rate, recv_rate, total_rate))
            self.connection.commit()
            cursor.close()
        except Error as e:
            logging.error(f"Error inserting alert: {e}")
            # Try to reconnect if connection is lost
            if not self.connection.is_connected():
                self.create_connection()

class EmailNotifier:
    def __init__(self, config):
        self.config = config
        self.last_alert_time = {}
        
    def send_email(self, subject, body, alert_type):
        # Rate limiting: don't send the same alert type more than once every 10 minutes
        current_time = time.time()
        if alert_type in self.last_alert_time and current_time - self.last_alert_time[alert_type] < 600:
            logging.info(f"Email alert suppressed due to rate limiting for {alert_type}")
            return False
            
        try:
            # Create message
            msg = MIMEMultipart()
            msg['From'] = self.config['sender_email']
            msg['Subject'] = subject
            
            msg.attach(MIMEText(body, 'plain'))
            
            # Connect to SMTP server
            server = smtplib.SMTP(self.config['smtp_server'], self.config['smtp_port'])
            server.starttls()
            server.login(self.config['sender_email'], self.config['sender_password'])
            
            # Send to each receiver in the list
            text = msg.as_string()
            for receiver in self.config['receiver_email']:
                msg['To'] = receiver
                server.sendmail(self.config['sender_email'], receiver, text)
                logging.info(f"Email alert sent to: {receiver}")
            
            server.quit()
            
            self.last_alert_time[alert_type] = current_time
            logging.info(f"Email alert sent to all recipients: {subject}")
            return True
            
        except Exception as e:
            logging.error(f"Error sending email: {e}")
            return False

class NetworkSpikeMonitor:
    def __init__(self):
        self.last_bytes_sent = psutil.net_io_counters().bytes_sent
        self.last_bytes_recv = psutil.net_io_counters().bytes_recv
        self.last_check_time = time.time()
        self.data_rate_history = deque(maxlen=HISTORY_SIZE)
        self.spike_alerts = 0
        self.high_usage_alerts = 0
        
        # Initialize database and email components
        self.db_manager = DatabaseManager(DB_CONFIG)
        self.email_notifier = EmailNotifier(EMAIL_CONFIG)
        
    def calculate_data_rates(self):
        current_stats = psutil.net_io_counters()
        current_bytes_sent = current_stats.bytes_sent
        current_bytes_recv = current_stats.bytes_recv
        current_time = time.time()
        
        elapsed_time = current_time - self.last_check_time
        if elapsed_time <= 0:
            elapsed_time = 0.001  # Prevent division by zero
            
        sent_rate = (current_bytes_sent - self.last_bytes_sent) / elapsed_time
        recv_rate = (current_bytes_recv - self.last_bytes_recv) / elapsed_time
        total_rate = sent_rate + recv_rate
        
        # Update state
        self.last_bytes_sent = current_bytes_sent
        self.last_bytes_recv = current_bytes_recv
        self.last_check_time = current_time
        
        return sent_rate, recv_rate, total_rate
    
    def check_for_spike(self, current_rate):
        if len(self.data_rate_history) < HISTORY_SIZE:
            return False
            
        avg_rate = statistics.mean(self.data_rate_history)
        return current_rate > avg_rate * SPIKE_MULTIPLIER
    
    def monitor_network_usage(self):
        while True:
            try:
                sent_rate, recv_rate, total_rate = self.calculate_data_rates()
                current_time = datetime.now()
                
                # Add to history
                self.data_rate_history.append(total_rate)
                
                # Log current usage
                log_message = (f"Network Usage: Sent Rate = {sent_rate/1024:.2f}KB/s, "
                              f"Recv Rate = {recv_rate/1024:.2f}KB/s, "
                              f"Total Rate = {total_rate/1024:.2f}KB/s")
                print(log_message)
                logging.info(log_message)
                
                # Store in database
                is_high_usage = total_rate > DATA_RATE_THRESHOLD
                is_spike = self.check_for_spike(total_rate)
                
                self.db_manager.insert_network_usage(
                    current_time, sent_rate, recv_rate, total_rate, 
                    is_high_usage, is_spike
                )
                
                # Check for high data rate
                if is_high_usage:
                    self.high_usage_alerts += 1
                    alert_message = (f"ALERT: HIGH data rate detected! "
                                    f"Total Rate = {total_rate/1024/1024:.2f}MB/s")
                    print(alert_message)
                    logging.warning(alert_message)
                    
                    # Store alert in database
                    self.db_manager.insert_alert(
                        current_time, "HIGH_USAGE", alert_message, 
                        sent_rate, recv_rate, total_rate
                    )
                    
                    # Send email alert
                    email_subject = "Network Monitoring Alert: High Data Rate"
                    email_body = f"""Network monitoring system detected high data rate:
                    
                    Time: {current_time}
                    Sent Rate: {sent_rate/1024/1024:.2f} MB/s
                    Received Rate: {recv_rate/1024/1024:.2f} MB/s
                    Total Rate: {total_rate/1024/1024:.2f} MB/s
                    
                    Threshold: {DATA_RATE_THRESHOLD/1024/1024} MB/s
                    """
                    self.email_notifier.send_email(email_subject, email_body, "HIGH_USAGE")
                
                # Check for spike
                if is_spike:
                    self.spike_alerts += 1
                    avg_rate = statistics.mean(self.data_rate_history)
                    spike_message = (f"ALERT: Traffic spike detected! "
                                    f"Current Rate = {total_rate/1024/1024:.2f}MB/s, "
                                    f"Avg Rate = {avg_rate/1024/1024:.2f}MB/s, "
                                    f"Spike Multiplier = {SPIKE_MULTIPLIER}x")
                    print(spike_message)
                    logging.warning(spike_message)
                    
                    # Store alert in database
                    self.db_manager.insert_alert(
                        current_time, "SPIKE", spike_message, 
                        sent_rate, recv_rate, total_rate
                    )
                    
                    # Send email alert
                    email_subject = "Network Monitoring Alert: Traffic Spike"
                    email_body = f"""Network monitoring system detected a traffic spike:
                    
                    Time: {current_time}
                    Sent Rate: {sent_rate/1024/1024:.2f} MB/s
                    Received Rate: {recv_rate/1024/1024:.2f} MB/s
                    Total Rate: {total_rate/1024/1024:.2f} MB/s
                    Average Rate: {avg_rate/1024/1024:.2f} MB/s
                    Spike Multiplier: {SPIKE_MULTIPLIER}x
                    """
                    self.email_notifier.send_email(email_subject, email_body, "SPIKE")
                
                # Print summary every 10 checks
                if len(self.data_rate_history) % 10 == 0:
                    summary = (f"Summary: {self.spike_alerts} spike alerts, "
                              f"{self.high_usage_alerts} high usage alerts")
                    print(summary)
                    logging.info(summary)
                
                time.sleep(CHECK_INTERVAL)
                
            except Exception as e:
                error_message = f"Error in network monitoring: {str(e)}"
                print(error_message)
                logging.error(error_message)
                time.sleep(CHECK_INTERVAL)

def main():
    print("Starting Network Spike Monitoring System...")
    print(f"Settings: Threshold={DATA_RATE_THRESHOLD/1024/1024}MB/s, "
          f"Spike Multiplier={SPIKE_MULTIPLIER}x, "
          f"Check Interval={CHECK_INTERVAL}s")
    print(f"Email recipients: {', '.join(EMAIL_CONFIG['receiver_email'])}")
    logging.info("Network spike monitoring started")
    
    monitor = NetworkSpikeMonitor()
    monitor.monitor_network_usage()

if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nStopping Network Monitoring")
        logging.info("Network monitoring stopped by user")
    except Exception as e:
        error_message = f"Critical error: {str(e)}"
        print(error_message)
        logging.critical(error_message)