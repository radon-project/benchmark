// Simple sum benchmark - Go
// Expected output: 500500
package main

import "fmt"

func main() {
	total := 0
	for i := 1; i <= 1000; i++ {
		total = total + i
	}
	fmt.Println(total)
}
