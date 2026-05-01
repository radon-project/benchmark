// Prime sieve benchmark - Go
// Find all primes up to 10000
// Expected output contains: 1229 (count of primes)
package main

import "fmt"

func sieve(limit int) int {
	isPrime := make([]bool, limit+1)
	for i := range isPrime {
		isPrime[i] = true
	}
	isPrime[0] = false
	isPrime[1] = false

	for i := 2; i <= limit; i++ {
		if isPrime[i] {
			for j := i * 2; j <= limit; j += i {
				isPrime[j] = false
			}
		}
	}

	count := 0
	for _, p := range isPrime {
		if p {
			count++
		}
	}
	return count
}

func main() {
	fmt.Println(sieve(10000))
}
