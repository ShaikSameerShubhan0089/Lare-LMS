# Monitoring (CloudWatch)

Both services log JSON lines (`{"ts", "svc", "level", "msg", ...}`) to
`/var/log/lare/app.log` and `/var/log/lare/coding.log` (rotated daily by
`/etc/logrotate.d/lare`, installed by `deploy/install-systemd.sh`).

1. Give the EC2 instance role the `CloudWatchAgentServerPolicy` managed policy.
2. Install and start the agent with this config:

       sudo apt install -y ./amazon-cloudwatch-agent.deb   # from the AWS docs for your arch
       sudo /opt/aws/amazon-cloudwatch-agent/bin/amazon-cloudwatch-agent-ctl \
         -a fetch-config -m ec2 -s -c file:/opt/lare/deploy/cloudwatch/agent.json

   Logs land in the `/lare/app`, `/lare/coding` and `/lare/nginx` log groups;
   memory, disk and swap usage in the `LARE` metric namespace.
3. Create the alarms once (see the header of `setup-alarms.sh` for the values):

       ALERT_EMAIL=... INSTANCE_ID=... ALB=... TARGET_GROUP=... RDS_ID=... \
       AWS_REGION=ap-south-1 bash deploy/cloudwatch/setup-alarms.sh

Alarms: ≥10 ERROR log lines in 5 min (app, coding), EC2 CPU > 85 % or status
check failed, memory > 90 %, disk > 85 %, ALB target 5xx > 20 per 5 min or
average latency > 2 s or an unhealthy target, RDS CPU > 80 %, free storage
< 2 GB, connections > 70. Each one emails the SNS topic on alarm and recovery.

Find a request: every response carries `X-Request-Id`; search it in Logs
Insights:

    fields @timestamp, svc, level, msg | filter @message like "<request id>"
