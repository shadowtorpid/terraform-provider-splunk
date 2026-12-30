terraform {
  required_providers {
    splunk = { source = "splunk/splunk" }
  }
}
provider "splunk" {
  url                  = "localhost:8089"
  username             = "admin"
  password             = "password"
  insecure_skip_verify = true
}
# As in the issue: both values end with the newline a heredoc adds.
resource "splunk_saved_searches" "heredoc" {
  name                       = "issue167 heredoc"
  search                     = <<-EOT
    ```managed via Terraform```

    index=main eventName="ConsoleLogin"
    | eval "Account ID" = aws_account_id
    | stats count by "Account ID"
    EOT
  actions                    = "email"
  action_email_to            = "fake@example.com"
  action_email_message_alert = <<-EOT
    The alert condition for '$name$' was triggered.

    Event name: $result.Event name$

    ----------------------
    $result._raw$
    EOT
}
# Control: the same values without the final newline.
resource "splunk_saved_searches" "chomped" {
  name                       = "issue167 chomped"
  search                     = chomp(splunk_saved_searches.heredoc.search)
  actions                    = "email"
  action_email_to            = "fake@example.com"
  action_email_message_alert = "line one\n\nline two"
}
