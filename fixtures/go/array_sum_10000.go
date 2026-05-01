// Array sum benchmark - Go
// Sum integers from 0 to 9999
// Expected output: 49995000
package main

import "fmt"

func main() {
	arr := make([]int, 10000)
	for i := 0; i < 10000; i++ {
		arr[i] = i
	}

	total := 0
	for _, x := range arr {
		total = total + x
	}
	fmt.Println(total)
}
