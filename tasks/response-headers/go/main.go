// Make one keyed request and print the usage and entitlement headers.
// Run: RUNDOWN_KEY=<your key> go run .   (standard library only)
// A header the server did not send prints as "(not sent)". Missing is not zero.
package main

import (
	"fmt"
	"net/http"
	"os"
	"time"
)

// Headers named in https://docs.therundown.io/rate-limits (Usage Headers).
var headers = []string{
	"X-Datapoints", "X-Datapoints-Used", "X-Datapoints-Remaining", "X-Datapoints-Limit",
	"X-Datapoints-Period", "X-Datapoints-Reset", "X-Tier", "X-Rate-Limit",
	"X-Data-Delay-Seconds", "X-Bookmakers", "X-Periods", "X-History-Access",
	"X-Live-Odds-Access", "X-Websocket-Access",
}

func main() {
	key := os.Getenv("RUNDOWN_KEY")
	if key == "" {
		fmt.Fprintln(os.Stderr, "Set RUNDOWN_KEY; see https://docs.therundown.io/quickstart")
		os.Exit(1)
	}
	const offset = 300 // minutes behind UTC: US Eastern standard time
	today := time.Now().UTC().Add(-offset * time.Minute).Format("2006-01-02")
	url := fmt.Sprintf("https://therundown.io/api/v2/sports/4/events/%s?offset=%d", today, offset) +
		"&affiliate_ids=19,22,23&market_ids=1&main_line=true&hide_closed=true"
	req, _ := http.NewRequest("GET", url, nil)
	req.Header.Set("X-TheRundown-Key", key)
	resp, err := (&http.Client{Timeout: 15 * time.Second}).Do(req)
	if err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	defer resp.Body.Close()
	fmt.Printf("HTTP %d\n", resp.StatusCode)
	for _, name := range headers {
		value := resp.Header.Get(name)
		if value == "" {
			value = "(not sent)"
		}
		fmt.Printf("%-26s %s\n", name+":", value)
	}
}
