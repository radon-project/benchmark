// String concatenation benchmark - Go
// Build a string by appending 'x' 1000 times
// Expected output length: 1000
package main

import "fmt"

func main() {
	result := ""
	for i := 0; i < 1000; i++ {
		result = result + "x"
	}
	fmt.Println(len(result))
}
