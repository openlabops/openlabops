// ==============================================================================
// OpenLabOps - L0 原子 CUE 型別與約束 (Atomic Definitions)
// File: schema/l0_atoms.cue
// Purpose: Reusable primitive constraints unified by L1 domain & L2 CLI schemas.
// ==============================================================================
package schema

#SafeName:       string & =~"^[a-zA-Z0-9._-]+$"
#NonEmptyString: string & != ""
#NonNegInt:      int & >= 0
#DiscoverStatus: "captured" | "retained" | "skipped" | "dry_run"
#GitWatchMode:   "fetch_only" | "auto_pull" | "disabled"
#GitWatchState:  "SYNCED" | "BEHIND" | "DIRTY_HOLD" | "AHEAD_HOLD" | "DIRTY_AHEAD_HOLD" | "DIVERGED_HOLD" | "PULL_ERR" | "FETCH_ERR" | "UNKNOWN"
