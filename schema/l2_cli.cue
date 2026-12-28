// ==============================================================================
// OpenLabOps - L2 CLI / API 邊界輸出合約 (Merged CLI Contracts)
// File: schema/l2_cli.cue
// Purpose: Merge L0 atoms & L1 domain objects into CLI/API JSON contracts
//          for boundary validation with `cue vet`.
// ==============================================================================
package schema

#DiscoverOutput: {
	out_dir: #NonEmptyString
	dry_run: bool
	total:   #NonNegInt
	results: [...#DiscoverResultItem]
}

#NodeListOutput: {
	online: bool
	source: string
	count:  #NonNegInt
	nodes:  [...{...}]
}

#GitWatchOutput: {
	hostname:   #NonEmptyString
	updated_at: #NonEmptyString
	timestamp:  #NonNegInt
	repos:      [...#GitWatchRepo]
}

#StatusOutput: {
	timestamp:             #NonEmptyString
	probe_elapsed_seconds: number & >= 0
	tools:                 #StatusToolsHealth
	ssh_keys: {
		keys:        [...{...}]
		auth_probes: {...}
	}
	authorized_keys_audit: {
		records: [...{...}]
		summary: #StatusAuthAuditSummary
	}
	nodes: {
		nodes: [...{...}]
	}
	git_watch:  #GitWatchSummary
	sync_drift: #StatusSyncDrift
}

#ActionDispatchOutput: {
	tool:    #SafeName
	action:  #NonEmptyString
	dry_run: bool
	ok:      bool
	target:  string
	message: string
}

#SetupListOutput: {
	tool:  "lab-setup"
	mode:  "gitea" | "local"
	count: #NonNegInt
	steps: [...#SetupStepItem]
}

#EngineApiError: {
	code:    #NonEmptyString
	message: string
}

#EngineApiResponse: {
	ok:     bool
	action: #NonEmptyString
	data:   _
	error:  null | #EngineApiError
}

#PullOutput: {
	ok:            bool
	dry_run?:      bool
	repo?:         string
	branch?:       string
	playbook?:     string
	key?:          string
	venv?:         string
	sparse_paths?: [...string]
	git_commands?: [...[...string]]
	ansible_command?: [...string]
	synced_stamp?: string
	stamp_written?: bool
	error?:        string
	step?:         string
}

#ExportSummary: {
	copy_count:    #NonNegInt
	skip_count:    #NonNegInt
	exclude_count: #NonNegInt
}

#ExportOutput: {
	ok:         bool
	profile:    #SafeName
	target_dir: #NonEmptyString
	dry_run:    bool
	summary:    #ExportSummary
	entries: [...{
		path:   string
		action: "copy" | "skip" | "exclude"
		reason: string
	}]
}
