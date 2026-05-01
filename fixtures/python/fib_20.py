# Fibonacci(20) benchmark - Python
# Expected output: 6765

def fib(n):
    if n <= 1:
        return n
    return fib(n - 1) + fib(n - 2)

print(fib(20))
