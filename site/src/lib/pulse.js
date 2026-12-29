/* What is new here, and the archive in numbers: the kit computes it at build time from this archive's own logs (kit/docs/whats-new.md).
   This file is the only Luwinski-specific part: which JSON is which, and the one count no log holds.
   The corrections list lives inside the register (register.json, drawn on /corrections/ by the kit's Corrections component) and
   carries no date, so it gives no card; the work list is the archive's own and is counted, not drawn. */
import { buildPulse } from "@daviddef/archive-kit/lib/pulse.js";
import { loadReceipts } from "@daviddef/archive-kit/lib/receipts.js";
import searched from "../data/searched.json";
import register from "../data/register.json";
import worklist from "../data/worklist.json";
import snapshots from "../data/snapshots.json";
import { livingGuard } from "./pulse-living.js";

export const pulse = buildPulse({
  searched, worklist,
  corrections: register.corrections,
  counts: { people: register.people.length },
  // v3: the archive's withheld people (the register's own living / named-only flags, src/lib/pulse-living.js), kept out of the people strip, the chips and the feed;
  // and the rows of its published snapshots (data/snapshots.json), so a research row that names one shows its small thumbnail. Neither adds anything to the page unless a row matches.
  living: livingGuard(register.people),
  snapshots: snapshots.rows,
  // The Record Atlas's receipts for this archive's rows (kit/docs/whats-new-receipts.md). null on any failure, never throws, never fails a build.
  receipts: await loadReceipts("luwinski"),
});
