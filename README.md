# OSINT Tool

A simple OSINT tool with a web interface that collects publicly available information about a username, an email address or a phone number.

## Features

- Username: checks 10 public sites (GitHub, Reddit, Medium, Behance, Dev.to, GitLab, Pinterest, Dribbble, Keybase, Hacker News) and shows whether the username exists there.
- Email: checks the address format, looks up the domain's MX records to see if it can receive mail, and checks for a Gravatar profile.
- Phone: parses the number and shows whether it is valid, its country, carrier, line type and timezone.

## Requirements

Python 3.10 or newer, plus the packages in requirements.txt.

## Installation

pip install -r requirements.txt

## Usage

python app.py

Then open http://127.0.0.1:5000 in your browser.

## Project structure

- app.py: Flask web interface
- username.py: username scan
- sites.json: sites and URL patterns used by the username scan
- email_check.py: email checks
- phone_check.py: phone number analysis
- requirements.txt: Python dependencies
