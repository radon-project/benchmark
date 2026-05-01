// Fibonacci(25) benchmark - Go
// Expected output: 75025
package main

import "fmt"

func fib(n int) int {
	if n <= 1 {
		return n
	}
	return fib(n-1) + fib(n-2)
}

func main() {
	fmt.Println(fib(25))
}
