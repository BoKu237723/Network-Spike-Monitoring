**Network Spike Monitoring System**



A Python-based network monitoring tool that tracks network usage, detects high traffic conditions, and alerts administrators via email and database logging.

Features



**Real-time Network Monitoring** 

Continuously monitors sent and received network data rates



**Anomaly Detection**

* High usage alerts when traffic exceeds a configurable threshold
* Traffic spike detection based on historical average comparison



Multiple Alert Channels:

* Database logging (MySQL)
* Email notifications with rate limiting
* Console output and log file



**Requirements**

* Python 3.6+
* psutil
* mysql-connector-python



pip install psutil mysql-connector-python



**System Requirements**

* MySQL database server (Create a MySQL database named 001\_network\_monitor)
* SMTP email server access (Gmail supported by default)



**Database Configuration**

Update the DB\_CONFIG dictionary with your database credentials:

DB\_CONFIG = {

&nbsp;   'host': 'your\_database\_host',

&nbsp;   'database': '001\_network\_monitor',

&nbsp;   'user': 'your\_username',

&nbsp;   'password': 'your\_password'

}



**Email Configuration**

Update the EMAIL\_CONFIG dictionary with your SMTP settings:

python



EMAIL\_CONFIG = {

&nbsp;   'smtp\_server': 'your\_smtp\_server',

&nbsp;   'smtp\_port': 587,

&nbsp;   'sender\_email': 'your\_email@gmail.com',

&nbsp;   'sender\_password': 'your\_app\_password',  # Use app password for Gmail

&nbsp;   'receiver\_email': \['recipient1@example.com', 'recipient2@example.com']

}



**Monitoring Parameters**



Adjust these constants as needed:

* DATA\_RATE\_THRESHOLD: High usage threshold (default: 10 KB/s)
* SPIKE\_MULTIPLIER: Spike detection multiplier (default: 2.0x average)
* HISTORY\_SIZE: Number of historical data points for average calculation
* CHECK\_INTERVAL: Monitoring frequency in seconds





**The system creates two tables automatically**



network\_usage Table

* id: Auto-increment primary key
* timestamp: Date and time of measurement
* sent\_rate: Data sent rate (bytes/s)
* recv\_rate: Data received rate (bytes/s)
* total\_rate: Total data rate (bytes/s)
* is\_high\_usage: Boolean flag for high usage
* is\_spike: Boolean flag for traffic spikes



alerts Table

* id: Auto-increment primary key
* timestamp: Date and time of alert
* alert\_type: Type of alert (HIGH\_USAGE or SPIKE)
* message: Detailed alert message
* sent\_rate, recv\_rate, total\_rate: Network rates at alert time



**Usage**

* Start Monitoring: Execute the script to begin monitoring
* Real-time Output: View current network rates and alerts in console
* Log Files: Check network\_monitor.log for detailed logs
* Database Records: All measurements and alerts are stored in MySQL
* Email Alerts: Receive notifications for high usage and spike events



**Alert Types**

* High Usage Alert
* Triggered when total network rate exceeds DATA\_RATE\_THRESHOLD
* Traffic Spike Alert
* Triggered when current network rate exceeds the historical average by SPIKE\_MULTIPLIER
* Rate Limiting



Email alerts include rate limiting to prevent notification spam:

Same alert types are limited to one email every 10 minutes

All alerts are still logged to database and console



**Stopping the Monitor**

Press Ctrl+C to gracefully stop the monitoring process. The system will log the shutdown event.



**Troubleshooting**

* Database Connection Issues: Verify MySQL is running and credentials are correct
* Email Delivery Problems: Check SMTP settings and authentication
* Permission Errors: Ensure script has necessary permissions for network monitoring
* High CPU Usage: Adjust CHECK\_INTERVAL if monitoring is too frequent



**Logging**

All events are logged to network\_monitor.log with timestamps, including:

* Measurement data    
* Alert triggers
* System errors
* Database operations
* Email notifications



**Customization**

Modify the constants and configuration sections to adapt to your specific needs

* Adjust thresholds for your network environment
* Add additional alert types
* Extend database schema for more metrics
* Integrate with other notification systems
