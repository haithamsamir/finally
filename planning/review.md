# Review against HEAD (14550e1)

The changes affect the implementation plan and Claude review workflow. No application code changed. Two issues could affect persisted data if the plan is implemented as written.

## High priority

### 1. The sample environment can bypass the database volume

**planning/PLAN.md lines 137, 518, 530**

The sample assigns an empty value to `DB_PATH`. Passing that file through `--env-file` overrides the image default of `/app/db/finally.db`. If the backend passes the empty filename through to SQLite, trades can land in a temporary database and disappear on restart.

Comment out the optional override and resolve blank values to the appropriate local or container default. Verify that a trade survives container recreation with the sample environment and the same named volume.

### 2. A failed initial quote can distort portfolio history

**planning/PLAN.md lines 178, 196, 265, 491–492**

The plan assumes every tracked holding has a quote and requires an immediate startup snapshot. Massive logs a failed poll and continues startup (backend/app/market/massive_client.py lines 46, 118–121). An existing holding can therefore lack a price. Summing only priced positions would turn a temporary outage into an apparent loss on the chart.

Expose incomplete valuations in the API and header. Defer snapshots until all holdings have quotes, including after a trade in another symbol. Test startup with a failed first poll followed by recovery and check that history contains no partial valuation.

## Medium priority

### 3. Selling an unwatched holding adds it back

**planning/PLAN.md lines 182, 336, 564**

Buy AAPL, remove it from the watchlist, then sell the entire position. The automatic addition before every trade restores AAPL to the watchlist, so the removal condition never fires and the specified tracking test fails. Limit automatic additions to buys. Verify that a partial sale keeps the symbol tracked but unwatched and a full sale stops tracking it.

### 4. The stream can include a removed ticker

**planning/PLAN.md lines 196, 217**

The plan describes the stream as the current tracked set and says the backend needs no changes. If a ticker is removed while Massive is fetching snapshots, the completed request writes it back into the cache unconditionally (backend/app/market/massive_client.py lines 94–108). Reject results for symbols that are no longer tracked. Test by pausing a poll, removing an unheld symbol, then completing the poll and inspecting the next event.

## Low priority

### 5. The portfolio example overstates the total by $5

**planning/PLAN.md lines 311–322**

The example shows $8,095.00 cash and one position worth $1,952.50. Change `total_value` from $10,052.50 to $10,047.50 so the API example agrees with the client calculation and the $47.50 gain.

### 6. The Stop hook can review its own output

**.claude/settings.json line 13**

Each run leaves planning/review.md among the changes visible to the next review. Exclude that path explicitly from the prompt so an unchanged tree does not accumulate feedback on earlier reports. Check two consecutive runs with identical source changes.

## Verification

Inspected the tracked diff, untracked workflow and review files, and Massive polling code. Parsed the settings JSON and ran `git diff HEAD --check` successfully. No application tests, container runs, or live hook executions were performed.
