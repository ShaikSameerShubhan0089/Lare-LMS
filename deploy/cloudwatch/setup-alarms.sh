#!/usr/bin/env bash
# One-time: CloudWatch alarms for the LARE box, emailed through an SNS topic.
# Safe to re-run (every call below is create-or-update).
#
#   ALERT_EMAIL=ops@example.com \
#   INSTANCE_ID=i-0123... \
#   ALB=app/lare-alb/0123abcd... TARGET_GROUP=targetgroup/lare-tg/0123abcd... \
#   RDS_ID=lare-db \
#   AWS_REGION=ap-south-1 bash deploy/cloudwatch/setup-alarms.sh
#
# ALB / TARGET_GROUP are the "app/..." and "targetgroup/..." suffixes of their
# ARNs. Leave any of ALB, RDS_ID unset to skip those alarms.
# Needs: aws CLI with cloudwatch:*, logs:PutMetricFilter, sns:* permissions,
# and the CloudWatch agent running with deploy/cloudwatch/agent.json.
set -euo pipefail
: "${ALERT_EMAIL:?set ALERT_EMAIL}" "${INSTANCE_ID:?set INSTANCE_ID}" "${AWS_REGION:?set AWS_REGION}"
export AWS_REGION

topic=$(aws sns create-topic --name lare-alerts --query TopicArn --output text)
aws sns subscribe --topic-arn "$topic" --protocol email --notification-endpoint "$ALERT_EMAIL" >/dev/null
echo "SNS topic $topic (confirm the subscription email)"

alarm() {  # name, namespace, metric, stat, threshold, comparison, periods, dimensions...
  local name=$1 ns=$2 metric=$3 stat=$4 thr=$5 cmp=$6 periods=$7; shift 7
  local dims=(); [[ $# -gt 0 ]] && dims=(--dimensions "$@")
  aws cloudwatch put-metric-alarm --alarm-name "lare-$name" --namespace "$ns" \
    --metric-name "$metric" --statistic "$stat" --period 300 --evaluation-periods "$periods" \
    --threshold "$thr" --comparison-operator "$cmp" --treat-missing-data notBreaching \
    --alarm-actions "$topic" --ok-actions "$topic" "${dims[@]}"
  echo "  alarm lare-$name"
}

# ---- application errors: any ERROR line in the app's JSON logs ----------------
for svc in app coding; do
  aws logs put-metric-filter --log-group-name "/lare/$svc" --filter-name "lare-$svc-errors" \
    --filter-pattern '{ $.level = "ERROR" }' \
    --metric-transformations "metricName=${svc}_errors,metricNamespace=LARE,metricValue=1,defaultValue=0"
  alarm "$svc-errors" LARE "${svc}_errors" Sum 10 GreaterThanOrEqualToThreshold 1
done

# ---- the box ------------------------------------------------------------------
alarm cpu-high    AWS/EC2 CPUUtilization      Average 85 GreaterThanThreshold 3 "Name=InstanceId,Value=$INSTANCE_ID"
alarm status      AWS/EC2 StatusCheckFailed   Maximum 0  GreaterThanThreshold 2 "Name=InstanceId,Value=$INSTANCE_ID"
alarm memory-high LARE    mem_used_percent    Average 90 GreaterThanThreshold 3 "Name=InstanceId,Value=$INSTANCE_ID"
alarm disk-high   LARE    disk_used_percent   Maximum 85 GreaterThanThreshold 1 "Name=InstanceId,Value=$INSTANCE_ID"

# ---- load balancer --------------------------------------------------------------
if [[ -n "${ALB:-}" ]]; then
  alarm alb-5xx      AWS/ApplicationELB HTTPCode_Target_5XX_Count Sum 20 GreaterThanThreshold 1 "Name=LoadBalancer,Value=$ALB"
  alarm alb-latency  AWS/ApplicationELB TargetResponseTime Average 2 GreaterThanThreshold 3 "Name=LoadBalancer,Value=$ALB"
  if [[ -n "${TARGET_GROUP:-}" ]]; then
    alarm alb-unhealthy AWS/ApplicationELB UnHealthyHostCount Maximum 0 GreaterThanThreshold 2 \
      "Name=LoadBalancer,Value=$ALB" "Name=TargetGroup,Value=$TARGET_GROUP"
  fi
fi

# ---- database -------------------------------------------------------------------
if [[ -n "${RDS_ID:-}" ]]; then
  alarm rds-cpu         AWS/RDS CPUUtilization      Average 80 GreaterThanThreshold 3 "Name=DBInstanceIdentifier,Value=$RDS_ID"
  alarm rds-storage-low AWS/RDS FreeStorageSpace    Minimum 2000000000 LessThanThreshold 1 "Name=DBInstanceIdentifier,Value=$RDS_ID"
  alarm rds-connections AWS/RDS DatabaseConnections Maximum 70 GreaterThanThreshold 2 "Name=DBInstanceIdentifier,Value=$RDS_ID"
fi
echo "done"
