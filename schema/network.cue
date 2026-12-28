package schema

// OpenLabOps Network Topology Specification (Flat LAN)
// Single flat subnet for standard open-source homelab operations.

#Subnet: {
	name:                   string
	cidr:                   string
	description:            string
	zone:                   string
	sync_mode:              "push" | "pull" | "none"
	require_key_passphrase: bool
	allowed_inbound_from:   [...string]
}

#CanonicalNetworkTables: {
	flat_lan: #Subnet & {
		name:                   "flat_lan"
		cidr:                   "192.168.1.0/24"
		description:            "Standard Flat Local Area Network"
		zone:                   "lan"
		sync_mode:              "push"
		require_key_passphrase: false
		allowed_inbound_from:   ["flat_lan"]
	}
}

// Push/Pull Global Policy derived from #CanonicalNetworkTables
// Note: push_subnets = managed target range; push_source_ips = actual Push Runner origin(s) for `from="..."`
#PushPullPolicy: {
	push_subnets:    [for _, s in #CanonicalNetworkTables if s.sync_mode == "push" {s.cidr}]
	pull_subnets:    [for _, s in #CanonicalNetworkTables if s.sync_mode == "pull" {s.cidr}]
	push_source_ips: [...string]
}

network_tables: #CanonicalNetworkTables
push_pull_policy: #PushPullPolicy & {
	push_source_ips: ["192.168.1.10"]
}

