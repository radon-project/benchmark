# Prime sieve benchmark - Python
# Find all primes up to 10000
# Expected output contains: 1229 (count of primes)

def sieve(limit):
    is_prime = [True] * (limit + 1)
    is_prime[0] = is_prime[1] = False
    
    for i in range(2, limit + 1):
        if is_prime[i]:
            for j in range(i * 2, limit + 1, i):
                is_prime[j] = False
    
    return sum(is_prime)

print(sieve(10000))
