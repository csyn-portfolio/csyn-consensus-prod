# xrpl-daily-page.tf — email when the daily source check needs a person.
#
# .github/workflows/xrpl-daily-check.yml writes ONE log entry when it opens
# the xrpl-daily issue, when the finding fingerprint changes, or when a
# previous write did not finish (the issue still carries page-pending).
# A clear day writes nothing. The same finding on a later day writes nothing.
#
# This is a log-match alert, not a threshold. A daily gauge either re-emails
# every morning or stays silent when the finding changes. One log entry is
# one email. The channel is the same pete@cloudsyn.net channel as the node
# alerts (local.alert_channels). Slack is included only when that token is set.
#
# Identity is v1-xrpl-daily, roles/logging.logWriter only. It is not
# ledger-apply and it is not v1-net-visibility, so this job cannot write the
# network-visibility series and cannot apply or reset the VM. logWriter can
# insert a log entry; the workflow is main-gated and is the only caller.
# The email is not live until this file is applied. The workflow write before
# that apply fails, leaves page-pending, and retries on the next run.

locals {
  xrpl_daily_log = "projects/${module.validator.project_id}/logs/xrpl-daily-check"
}

resource "google_service_account" "xrpl_daily" {
  project      = module.validator.project_id
  account_id   = "v1-xrpl-daily"
  display_name = "validator1 XRPL daily check page"
  description  = "GitHub Actions xrpl-daily-check. Writes one log entry when a finding needs a person."
}

resource "google_project_iam_member" "xrpl_daily_log_writer" {
  project = module.validator.project_id
  role    = "roles/logging.logWriter"
  member  = "serviceAccount:${google_service_account.xrpl_daily.email}"
}

# Same repo principal the network-visibility writer uses. The plan WIF
# provider already accepts this repository. This binding is what lets the
# daily workflow impersonate this account and no other.
resource "google_service_account_iam_member" "xrpl_daily_wif" {
  service_account_id = google_service_account.xrpl_daily.name
  role               = "roles/iam.workloadIdentityUser"
  member             = "principalSet://iam.googleapis.com/projects/341505610865/locations/global/workloadIdentityPools/csyn-platform-pool/attribute.repository/csyn-portfolio/csyn-consensus-prod"
}

resource "google_monitoring_alert_policy" "xrpl_daily_needs_you" {
  project      = module.validator.project_id
  display_name = "XRPL daily check needs you"
  combiner     = "OR"
  severity     = "WARNING"

  conditions {
    display_name = "XRPL daily source check needs a decision"
    condition_matched_log {
      filter = "logName=\"${local.xrpl_daily_log}\" AND jsonPayload.event=\"needs_attention\""
      # fingerprint is extracted so a new finding is a new notification
      # even when the title text is unchanged. Monitoring treats each
      # combination of extracted values as its own notification rule.
      label_extractors = {
        title       = "EXTRACT(jsonPayload.title)"
        issue_url   = "EXTRACT(jsonPayload.issue_url)"
        fingerprint = "EXTRACT(jsonPayload.fingerprint)"
      }
    }
  }

  notification_channels = local.alert_channels
  # REQUIRED for condition_matched_log. 300s is the floor. The check runs
  # once a day, so the limit does not collapse two real findings.
  alert_strategy {
    notification_rate_limit { period = "300s" }
  }

  documentation {
    mime_type = "text/markdown"
    # $${ is a Terraform escape. Monitoring receives ${log.extracted_label.*}.
    subject = "$${log.extracted_label.title}"
    content = <<-EOT
$${log.extracted_label.title}

Nothing in this check deploys.

Open the issue and comment exactly: approved
$${log.extracted_label.issue_url}

That comment records consent. It does not run apply, merge, or reset the VM.

https://github.com/csyn-portfolio/csyn-consensus-prod/issues?q=is%3Aopen+label%3Axrpl-daily
EOT
  }
}
