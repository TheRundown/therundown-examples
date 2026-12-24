// The smallest keyed V2 request: today's NBA moneylines from three books.
// Run: RUNDOWN_KEY=<your key> go run .   (standard library only)
package main

import (
	"encoding/json"
	"fmt"
	"net/http"
	"os"
	"time"
)

type quote struct {
	Price    float64 `json:"price"`
	ClosedAt string  `json:"closed_at"`
}

type body struct {
	Events []struct {
		EventDate string `json:"event_date"`
		Teams     []struct {
			Name string `json:"name"`
		} `json:"teams"`
		Markets []struct {
			Participants []struct {
				Name  string `json:"name"`
				Lines []struct {
					Prices map[string]quote `json:"prices"`
				} `json:"lines"`
			} `json:"participants"`
		} `json:"markets"`
	} `json:"events"`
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
	delay := resp.Header.Get("X-Data-Delay-Seconds")
	if delay == "" {
		delay = "(not sent)"
	}
	fmt.Printf("HTTP %d  X-Datapoints: %s  X-Data-Delay-Seconds: %s\n", resp.StatusCode, resp.Header.Get("X-Datapoints"), delay)
	if resp.StatusCode != 200 {
		os.Exit(1)
	}
	var b body
	if err := json.NewDecoder(resp.Body).Decode(&b); err != nil {
		fmt.Fprintln(os.Stderr, err)
		os.Exit(1)
	}
	if len(b.Events) == 0 {
		fmt.Printf("No NBA games on %s. Try another date or sport ID.\n", today)
	}
	for i, e := range b.Events {
		if i == 3 || len(e.Teams) < 2 {
			break
		}
		fmt.Printf("\n%s @ %s  (%s)\n", e.Teams[0].Name, e.Teams[1].Name, e.EventDate)
		for _, m := range e.Markets {
			for _, p := range m.Participants {
				for _, l := range p.Lines {
					for book, q := range l.Prices {
						if q.ClosedAt != "" {
							continue // V2 marks a closed price with closed_at
						}
						fmt.Printf("  %-24s book %s  %+g\n", p.Name, book, q.Price)
					}
				}
			}
		}
	}
}
