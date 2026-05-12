import os

import requests


def send_otp_email(recipient_email, otp, name=None):
    html = f"""
        <!DOCTYPE html>
        <html>
        <head>
        <meta charset="UTF-8">
        </head>
        <body style="margin:0; padding:0; font-family: Arial, sans-serif; background-color:#f4f4f4;">

        <table align="center" width="100%" style="max-width:600px; margin:auto; background:#ffffff; border-radius:10px; overflow:hidden; box-shadow:0 4px 10px rgba(0,0,0,0.1);">

            <tr>
            <td style="background:#F98025; padding:20px; text-align:center; color:white;">
                <h2 style="margin:0; font-weight:bold;">
                    Bench<span style="font-weight:lighter;">Newz</span>
                </h2>
                <p style="margin:5px 0 0;">Secure Email Verification</p>
            </td>
            </tr>

            <tr>
            <td style="padding:30px; text-align:center; color:#333;">
                <h3 style="margin-bottom:10px;">Your OTP Code</h3>
                <p style="font-size:14px; color:#777;">
                Use the following One-Time Password (OTP) to verify your email address.
                </p>

                <div style="margin:25px 0;">
                <span style="
                    display:inline-block;
                    font-size:28px;
                    letter-spacing:6px;
                    font-weight:bold;
                    background:#f0f4ff;
                    padding:15px 25px;
                    border-radius:8px;
                    color:#F98025;
                ">
                    {otp}
                </span>
                </div>

                <p style="font-size:13px; color:#999;">
                This OTP is valid for 5 minutes. Do not share it with anyone.
                </p>
            </td>
            </tr>

            <tr>
            <td style="background:#f9f9f9; padding:15px; text-align:center; font-size:12px; color:#aaa;">
                If you didn???t request this, you can safely ignore this email.
                <br><br>
                BenchNewz - Made with ?????? by Code Monks!
            </td>
            </tr>

        </table>

        </body>
        </html>
    """

    payload = {
        "sender": {"name": "BenchNewz", "email": "benchnewz@gmail.com"},
        "to": [{"email": recipient_email, "name": name or "User"}],
        "subject": "Your Login OTP - BenchNewz",
        "htmlContent": html,
    }

    response = requests.post(
        "https://api.brevo.com/v3/smtp/email",
        headers={
            "api-key": os.getenv("BREVO_API_KEY"),
            "Content-Type": "application/json",
        },
        json=payload,
    )

    if response.status_code not in (200, 201):
        raise Exception(f"Brevo error {response.status_code}: {response.text}")
