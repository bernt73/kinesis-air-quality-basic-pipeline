output "producer_role_arn" {
  description = "Execution role ARN for the producer Lambda."
  value       = aws_iam_role.producer.arn
}

output "processor_role_arn" {
  description = "Execution role ARN for the processor Lambda."
  value       = aws_iam_role.processor.arn
}

output "summary_role_arn" {
  description = "Execution role ARN for the summary Lambda."
  value       = aws_iam_role.summary.arn
}

output "firehose_role_arn" {
  description = "Delivery role ARN for the Firehose stream."
  value       = aws_iam_role.firehose.arn
}
