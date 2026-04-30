import codecs

# Read the file with different encodings to find the correct one
encodings_to_try = ['utf-8-sig', 'big5', 'gb2312', 'gbk', 'cp950', 'latin-1']

filepath = r'C:\Users\Administrator\Documents\Telegram_PY\telegram-bot\logs\bot.log'

for encoding in encodings_to_try:
    try:
        with codecs.open(filepath, 'r', encoding=encoding) as f:
            content = f.read()
        print(f"Successfully read with encoding: {encoding}")
        # Write back with UTF-8
        with codecs.open(filepath, 'w', encoding='utf-8') as f:
            f.write(content)
        print(f"Converted to UTF-8 successfully")
        break
    except UnicodeDecodeError as e:
        print(f"Failed with {encoding}: {e}")
        continue
    except Exception as e:
        print(f"Error with {encoding}: {e}")
        continue
else:
    print("Could not decode file with any of the tried encodings")
