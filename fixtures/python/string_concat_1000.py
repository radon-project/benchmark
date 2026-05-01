# String concatenation benchmark - Python
# Build a string by appending 'x' 1000 times
# Expected output length: 1000

result = ""
for i in range(1000):
    result = result + "x"
print(len(result))
