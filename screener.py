name: Run Stock Screener
on:
  workflow_dispatch:
  schedule:
    # Runs every 10 mins during NSE market hours (UTC 03:45 to 10:00 = IST 9:15 AM to 3:30 PM)
    - cron: '*/10 3-10 * * 1-5'

jobs:
  scan:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with:
          python-version: '3.11'
      - run: pip install -r requirements.txt
      - env:
          TELEGRAM_BOT_TOKEN: ${{ secrets.TELEGRAM_BOT_TOKEN }}
          TELEGRAM_CHAT_ID: ${{ secrets.TELEGRAM_CHAT_ID }}
        run: python screener.py
