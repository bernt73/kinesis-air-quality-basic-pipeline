output "producer_function_name" {
  value = aws_lambda_function.producer.function_name
}

output "processor_function_name" {
  value = aws_lambda_function.processor.function_name
}

output "summary_function_name" {
  value = aws_lambda_function.summary.function_name
}
