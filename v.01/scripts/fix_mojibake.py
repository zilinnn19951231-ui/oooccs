import codecs

filepath = r'C:\Users\Administrator\Documents\Telegram_PY\telegram-bot\logs\bot.log'

# Read as latin-1 (this is the current broken state)
with codecs.open(filepath, 'r', encoding='latin-1') as f:
    content = f.read()

# Fix mojibake: decode as latin-1, then encode to latin-1, then decode as utf-8
# This reverses the double-encoding error
fixed_content = content.encode('latin-1').decode('utf-8', errors='replace')

# Write back as UTF-8
with codecs.open(filepath, 'w', encoding='utf-8') as f:
    f.write(fixed_content)

print("Encoding fixed successfully!")
