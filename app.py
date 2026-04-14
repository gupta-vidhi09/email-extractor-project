import gspread
from google.oauth2.service_account import Credentials
from flask import Flask, render_template, request
import imaplib
import email
from email.utils import getaddresses, parsedate_to_datetime
from email.header import decode_header

app = Flask(__name__)

# ================= GOOGLE SHEETS =================
def upload_to_sheets(email_data):
    try:
        scope = [
            "https://www.googleapis.com/auth/spreadsheets",
            "https://www.googleapis.com/auth/drive"
        ]

        creds = Credentials.from_service_account_file("credentials.json", scopes=scope)
        client = gspread.authorize(creds)

        sheet = client.open_by_url("https://docs.google.com/spreadsheets/d/1wNnXMqQUUvAYAqieDDUbwK4VmWWdWEySX4-rsa6pbbQ/edit?usp=sharing")
        worksheet = sheet.sheet1

        worksheet.clear()
        worksheet.append_row(["Email", "Sent On"])

        rows = [[email, date] for email, date in email_data]
        worksheet.append_rows(rows)

        return sheet.url, None

    except Exception as e:
        print("Sheet Error:", str(e))
        return None, str(e)


# ================= ROUTE =================
@app.route("/", methods=["GET", "POST"])
def index():
    results = []
    sheet_link = None

    if request.method == "POST":
        EMAIL = request.form.get("email")
        PASSWORD = request.form.get("password")
        KEYWORD = request.form.get("keyword")

        try:
            mail = imaplib.IMAP4_SSL("imap.gmail.com")
            mail.login(EMAIL, PASSWORD)

            # ✅ USE SENT MAIL (important)
            mail.select('"[Gmail]/Sent Mail"')

            # ✅ USE GMAIL SEARCH (accurate)
            status, messages = mail.search(None, f'(TEXT "{KEYWORD}")')

            email_ids = messages[0].split()[-200:]

            email_dict = {}

            for eid in email_ids:
                status, msg_data = mail.fetch(eid, "(RFC822)")
                if status != "OK":
                    continue

                msg = email.message_from_bytes(msg_data[0][1])

                to_field = msg.get("To", "")
                addresses = getaddresses([to_field])

                raw_date = msg.get("Date")

                try:
                    parsed_date = parsedate_to_datetime(raw_date)
                    formatted_date = parsed_date.strftime("%Y-%m-%d %H:%M")
                except:
                    formatted_date = "Unknown"

                for _, addr in addresses:
                    if addr:
                        email_dict[addr.lower()] = formatted_date

            mail.logout()

            results = sorted(email_dict.items())

            if not results:
                results = ["No matching emails found. Try simple keyword like 'test' or 'project'"]

            if results and not isinstance(results[0], str):
                sheet_link, sheet_error = upload_to_sheets(results)

        except imaplib.IMAP4.error:
            results = ["Login failed. Use App Password."]
        except Exception as e:
            results = [f"Error: {str(e)}"]

    return render_template("index.html", results=results, sheet_link=sheet_link)


if __name__ == "__main__":
    app.run(debug=True)