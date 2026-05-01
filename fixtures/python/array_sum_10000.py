# Array sum benchmark - Python
# Sum integers from 0 to 9999
# Expected output: 49995000

arr = list(range(10000))
total = 0
for x in arr:
    total = total + x
print(total)
