// ==============================================================================
// OpenLabOps - L1 業務物件 CUE 組合 (Composed Domain Objects)
// File: schema/l1_domain.cue
// Purpose: Compose L0 atomic constraints into reusable domain structures.
// ==============================================================================
package schema

#DiscoverResultItem: {
	name:   #SafeName
	ip:     #NonEmptyString
	status: #DiscoverStatus
	output: #NonEmptyString
}

#GitWatchRepo: {
	name:        #NonEmptyString
	path:        #NonEmptyString
	branch:      string
	mode:        #GitWatchMode
	state:       #GitWatchState
	dirty_count: #NonNegInt
	ahead:       #NonNegInt
	behind:      #NonNegInt
	pulled:      bool
	fetch_ok:    bool
	error:       string
	hold_reason: string
	checked_at:  string
}

#GitWatchSummary: {
	items:        [...{...}]
	hold_items:   [...{...}]
	behind_items: [...{...}]
	error_items:  [...{...}]
	synced_count: #NonNegInt
}

#StatusToolsHealth: {
	local_version:  string
	remote_version: string
	version_status: string
	total_links:    #NonNegInt
	ok_links:       #NonNegInt
	missing_links:  [...string]
	broken_links:   [...string]
	token_status:   string
	token_loaded:   bool
}

#StatusAuthAuditSummary: {
	total_nodes:            #NonNegInt
	total_keys:             #NonNegInt
	authorized_count:       #NonNegInt
	residual_count:         #NonNegInt
	rogue_count:            #NonNegInt
	policy_violation_count: #NonNegInt
	has_rogue_keys:         bool
}

#StatusSyncDrift: {
	ssh_drift:          [...{...}]
	token_drift:        [...{...}]
	expected_commit:    string
	expected_token_sha: string
}

#SetupStepItem: {
	id:          #SafeName
	name:        #NonEmptyString
	description: string
	enabled:     bool
}
