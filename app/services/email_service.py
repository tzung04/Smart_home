import aiosmtplib
import certifi
import ssl
from email.mime.text import MIMEText
from app.config import settings 

class EmailService:

    async def send_email(self, to: str, subject: str, body: str):

        msg = MIMEText(body, 'plain', 'utf-8') 
        msg["Subject"] = subject
        msg["From"] = settings.SMTP_FROM
        msg["To"] = to

        context = ssl.create_default_context(cafile=certifi.where())

        try:
            await aiosmtplib.send(
                msg,
                hostname=settings.SMTP_HOST,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USER,
                password=settings.SMTP_PASS,
                use_tls=False,
                start_tls=True,
                tls_context=context
            )
            print(f"Email sent to {to}")
        except Exception as e:
            print(f"Failed to send email: {e}")
            raise e

email_service = EmailService()