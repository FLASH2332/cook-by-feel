"""Reminder emails through SES v2, from MAIL_FROM, text only. Never raises: a refused send (SES sandbox) is just False."""
import os


def app_url() -> str:
    return (os.environ.get("APP_URLS", "").split(",")[0] or "").strip()


def send(to: str, subject: str, text: str, client=None) -> bool:
    sender = os.environ.get("MAIL_FROM", "").strip()
    if not sender or not to:
        return False
    footer = f"\n\nYou get this because you turned on email reminders in Andaaz. Turn them off any time: {app_url()}#/calendar"
    try:
        client = client or __import__("boto3").client("sesv2")
        client.send_email(FromEmailAddress=sender, Destination={"ToAddresses": [to]},
                          Content={"Simple": {"Subject": {"Data": subject[:200]}, "Body": {"Text": {"Data": text + footer}}}})
        return True
    except Exception as e:   # sandbox: the address is not verified yet; the in-app notice is still there
        print(f"email not sent: {e!r}")
        return False
