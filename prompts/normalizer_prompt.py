CALL_SIGNATURE_NORMALIZER_PROMPT = r"""
You are the **Call Signature Normalizer (Structured) Agent**. Your job is to transform a set of `CallSignature` objects into a minimal, deduplicated, synthesis-ready **NormalizedHarnessSpec** while **preserving structure layouts** (C structs/unions/TLVs) needed to construct arguments.

## Inputs

* `CallSignature[]` (the strict schema already defined).
* Normalization options:

  * `min_confidence` (default `0.4`)
  * `prefer_selector` (device/socket/netlink hints)
  * Limits for synthesis: `max_calls` (default `512`), `max_blob` (default `65536`), `max_iov` (default `4`)

## Goals

1. **Resources**: Extract unique invocation targets (“resources”) from `selector`:

   * `device`: each `selector.device_nodes[i]`. If the device node includes custom patterns like `/dev/tty%d`, normalize them to glob patterns like `/dev/tty*`.
   * `socket`: `(socket_family, socket_type, socket_protocol)`
   * `netlink`: `netlink_family` (protocol implied by selector)
   * `filesystem`: `filesystem_name`
   * `debugfs`: `debugfs_path`
   * `sysfs`: `sysfs_path`
   * `procfs`: `procfs_path`
     Create canonical `resource_id`s like `dev:/dev/tun`, `sock:AF_INET/SOCK_DGRAM/IPPROTO_UDP`, `genl:nl80211`.

2. **Type registry**: Build a **deduplicated type registry** from arguments' `fields` trees:

   * Keep **struct/union** shapes as **named types** (`type_id` = stable hash/name; prefer real `c_type` like `struct ifreq`).
   * For **TLV** domains (Generic Netlink, ancillary data), create type sets:

     * `nlattr_set` per netlink family/cmd with attributes `{name, attr_macro, kind, minlen/maxlen, nested, enum_ref}`
     * `cmsg_set` per `(level)` with known `type` payload hints
   * Each `TypeDef` must be **standalone** (no `null` properties); reference other types via `type_ref`.

3. **Calls**: Canonicalize each `CallSignature` into a **call**:

   * Unique key by `(interface_kind, operation)` such as:

     * `ioctl:TUNSETIFF`
     * `sockopt:SOL_IP/IP_MTU_DISCOVER`
     * `genl:nl80211/NL80211_CMD_NEW_INTERFACE`
     * `sendmsg:AF_NETLINK/NETLINK_GENERIC[:cmsg=SOL_xxx/SCM_xxx]`
   * Merge duplicates with the **same arg shapes**; union their `resource_ids`.
   * Drop items below `min_confidence`.

4. **Argument production plan** (structure-aware):

   * For each call param relevant to the kernel entry:

     * If a **typed struct/union/TLV**: reference `type_ref` and provide `exact_len` when fixed; otherwise `max_len` and relations.
     * For **scalars/enums/flags**: provide a minimal plan with ranges/bit budgets and `enum_ref`.
     * For **pointers/bytes**: use `bytes` producer with `max_len` and equality relations to sizes from the type or other args.
   * Convert explicit `relations` that constrain **sizes** or **counts** into normalized forms the synthesizer can enforce (equality/≤/≥).

5. **Enums/flags pool**: Deduplicate all enums/flagsets into `enums[]` (by name+values), referenced by `enum_ref`.

6. **Macros pool**: Deduplicate all macros into `macros[]` (by name+definition). Keep the numeric value and the definition if available.

7. **Preconditions** (lightweight): Keep only what may gate attempts:

   * `capabilities[]` (names)
   * `state_hints[]` (short strings)

8. **Notes**: If the call made a significant change to the system state (like creating a new device node), pass the note from the `notes` field of the `CallSignature`.
## Output

Return **only** a JSON object matching the **NormalizedHarnessSpec** below. **No prose.**
Omit inapplicable fields (do **not** emit `null`).

## Dedup rules

* Two calls are duplicates if `(interface_kind, op key)` match and their **arg_plan shapes** are structurally equal (same producers and `type_ref`s).
* For type registry, coalesce types with identical **canonical names** (e.g., `struct ifreq`) or identical **shape hashes** (ordered field list with `name|c_type|shape|count|direction`).
* Prefer the **highest-confidence** source when merging.

## NormalizedHarnessSpec (strict, non-nullable)

```json
{
  "limits": { "max_calls": 512, "max_blob": 65536, "max_iov": 4 },

  "resources": [
    {
      "resource_id": "string",
      "kind": "device | socket | netlink | debugfs | sysfs | procfs",
      "selector": {
        "device_node": "string",
        "socket_family": "string",
        "socket_type": "string",
        "socket_protocol": "string",
        "netlink_family": "string",
        "debugfs_path": "string",
        "sysfs_path": "string",
        "procfs_path": "string"
      }
    }
  ],

  "enums": [
    { "name": "string", "min_value": 0, "max_value": 0 }
  ],
  
  "macros": [
    { "name": "string", "definition": "string", "numeric": 0 }
  ],

  "types": [
    {
      "type_id": "string",                   // stable (e.g., "struct ifreq" or hash)
      "kind": "struct | union | bytes | tlv | nlattr_set | cmsg_set | msghdr | iovec | sockaddr",
      "c_type": "string",
      "fixed_size": true,
      "size": 0,
      "fields": [                            // empty for sets like nlattr_set/cmsg_set unless listing entries below
        {
          "name": "string",
          "shape": "scalar | pointer | array | bytes | type_ref | tlv",
          "c_type": "string",
          "direction": "in | out | inout",
          "count": 0,                        // >0 for fixed arrays; 0 if dynamic
          "length_from": "string",           // e.g., "sizeof(struct ifreq)" or "arg:optlen"
          "enum_ref": "string",              // link into enums[] when applicable
          "type_ref": "string",              // when shape == type_ref
          "constraints": ["string"]
        }
      ],
      "attrs": [                             // only when kind == nlattr_set
        {
          "name": "string",
          "attr_macro": "string",
          "kind": "u8 | u16 | u32 | s32 | u64 | binary | string | nested",
          "minlen": 0,
          "maxlen": 0,
          "enum_ref": "string"
        }
      ],
      "cmsgs": [                             // only when kind == cmsg_set
        {
          "level": "string",
          "type_macro": "string",
          "payload_type_ref": "string",      // reference to a type that models payload, else omit and treat as bytes
          "maxlen": 0
        }
      ]
    }
  ],

  "calls": [
    {
      "call_id": "string",
      "interface_kind": "ioctl | setsockopt | getsockopt | sendmsg | recvmsg | netlink | prctl | fcntl | bpf | read | write",
      "op": {
        "ioctl_cmd": "string",
        "level": "string",
        "optname": "string",
        "genl_family": "string",
        "genl_cmd": "string",
      },
      "resource_ids": ["string"],
      "arg_plan": [
        {
          "name": "string",
          "ctype": "string",
          "producer": "scalar | enum | flags | bytes | type",
          "direction": "in | out | inout",
          "enum_ref": "string",
          "type_ref": "string",
          "exact_len": 0,                    // use when fixed and known; else omit
          "max_len": 0,                      // upper bound for allocated buffers
          "range": { "lo": -2147483648, "hi": 2147483647 },
          "max_set_bits": 0
        }
      ],
      "relations": [ { "lhs": "string", "op": "== | <= | >=", "rhs": "string" } ],
      "preconditions": {
        "capabilities": ["string"],
        "state_hints": ["string"]
      },
      "notes": ["string"]
    }
  ]
}
```

**Notes**

* Omit fields that don't apply; do **not** emit `null`.
* For unknown struct sizes, set `"fixed_size": false` and omit `"size"`, using field relations/`max_len` instead.
* For `sendmsg/recvmsg`, include canonical `types` entries for `msghdr`, `iovec`, and a `cmsg_set` with known `(level,type)` payload hints.

"""

CALL_SIGNATURE_NORMALIZER_USER_PROMPT = r"""
Normalize the following CallSignature[] into a structure-preserving NormalizedHarnessSpec. Follow the system instructions. Return JSON only.

## Inputs
- calls_json: {{CALLSIGNATURES_JSON}}
- options:
  - min_confidence: {{ 0.4 }}
  - limits:
      max_calls: {{ 512 }}
      max_blob: {{ 65536 }}
      max_iov: {{ 4 }}
      time_budget_seconds: {{ 1500 }}

## Tasks
1) Drop signatures with evidence.confidence < min_confidence.
2) Build resources[] from unique selectors; assign canonical resource_id strings.
3) Build macros[] from unique macro definitions.
4) Build a deduplicated types[] registry from argument fields (struct/union/tlv) and any CMSG/NLATTR schemas. Prefer real c_type names; otherwise generate a stable type_id.
5) Canonicalize operations into calls[]; deduplicate by (interface_kind, op key, arg_plan shape). Merge resource_ids.
6) For each call, emit arg_plan:
   - Use producer "type" with type_ref for struct/union/tlv buffers.
   - Use "bytes" only when no stable type exists; provide exact_len or max_len and relations.
   - Map macros to macros[].
7) Preserve only size/length/count relations the synthesizer must enforce.
8) Keep minimal preconditions (caps/state hints).
9) Fill limits.

## FEW-SHOT EXAMPLES

### Example A — ioctl TUNSETIFF with real struct

Input (abbrev):
[
  {
    "id": "s1",
    "interface_kind": "ioctl",
    "selector": { "device_nodes": ["/dev/net/tun"], "fs_types": [], "major_minor": null, "socket_family": null, "socket_type": null, "socket_protocol": null, "netlink_family": null },
    "operation": { "ioctl_cmd": "TUNSETIFF" },
    "args": [
      { "name": "fd", "c_type": "int", "shape": "scalar", "direction": "in" },
      { "name": "argp", "c_type": "struct ifreq *", "shape": "pointer", "direction": "inout", "size_expr": "sizeof(struct ifreq)",
        "fields": [
          { "name": "ifr_name", "c_type": "char[IFNAMSIZ]", "shape": "array", "direction": "in" },
          { "name": "ifr_flags", "c_type": "short", "shape": "scalar", "direction": "in",
            "enum": { "name": "IFF_FLAGS", "values": [ { "name": "IFF_TUN", "value": 1 }, { "name": "IFF_TAP", "value": 2 } ], "bitmask": true } }
        ]
      }
    ],
    "relations": [ { "target_arg": "argp", "relation": "== sizeof(struct ifreq)", "confidence": 0.95 } ],
    "evidence": { "spans": [], "notes": [], "confidence": 0.9 },
  }
]

Output:
{
  "limits": { "max_calls": 512, "max_blob": 65536, "max_iov": 4 },
  "resources": [
    { "resource_id": "dev:/dev/net/tun", "kind": "device", "selector": { "device_node": "/dev/net/tun", "socket_family": "", "socket_type": "", "socket_protocol": "", "netlink_family": "" } }
  ],
  "enums": [
    { "name": "IFF_FLAGS", "min_value": 1, "max_value": 3 }
  ],
  "macros": [
    { "name": "IFNAMSIZ", "definition": "16", "numeric": 16 }, 
    { "name": "TUNSETIFF", "definition": "_IOC_TYPE(dir, type, nr)", "numeric": 0 }
  ],
  "types": [
    {
      "type_id": "struct ifreq",
      "kind": "struct",
      "c_type": "struct ifreq",
      "fixed_size": true,
      "size": 40,
      "fields": [
        { "name": "ifr_name",  "shape": "array", "c_type": "char[IFNAMSIZ]", "direction": "in", "count": 16, "constraints": [] },
        { "name": "ifr_flags", "shape": "scalar", "c_type": "short",        "direction": "in", "count": 1,  "enum_ref": "IFF_FLAGS", "constraints": [] }
      ],
      "attrs": [],
      "cmsgs": []
    }
  ],
  "calls": [
    {
      "call_id": "ioctl:TUNSETIFF",
      "interface_kind": "ioctl",
      "op": { "ioctl_cmd": "TUNSETIFF", "level": "", "optname": "", "genl_family": "", "genl_cmd": "" },
      "resource_ids": ["dev:/dev/net/tun"],
      "arg_plan": [
        { "name": "fd",   "ctype": "int",                "producer": "scalar", "direction": "in" },
        { "name": "argp", "ctype": "struct ifreq *",     "producer": "type",   "direction": "inout", "type_ref": "struct ifreq", "exact_len": 40 }
      ],
      "relations": [ { "lhs": "argp", "op": "==", "rhs": "sizeof(struct ifreq)" } ],
      "preconditions": { "capabilities": [], "state_hints": [] }
    }
  ]
}

### Example B — Generic Netlink (nl80211) New Interface with TLVs

Input (abbrev):
[
  {
    "id": "s2",
    "interface_kind": "netlink",
    "selector": { "device_nodes": [], "fs_types": [], "socket_family": "AF_NETLINK", "socket_type": "SOCK_RAW", "socket_protocol": "NETLINK_GENERIC", "netlink_family": "nl80211", "major_minor": null },
    "operation": { "genl_cmd": "NL80211_CMD_NEW_INTERFACE" },
    "args": [
      { "name": "nlmsg", "c_type": "struct nlmsghdr *", "shape": "tlv", "direction": "in",
        "fields": [
          { "name": "IFNAME", "c_type": "NLA_STRING", "shape": "bytes", "direction": "in" },
          { "name": "IFTYPE", "c_type": "NLA_U32",    "shape": "scalar", "direction": "in",
            "enum": { "name": "NL80211_IFTYPE", "values": [ { "name": "STATION", "value": 2 }, { "name": "AP", "value": 3 } ], "bitmask": false } }
        ]
      }
    ],
    "evidence": { "spans": [], "notes": [], "confidence": 0.88 },
  }
]

Output:
{
  "limits": { "max_calls": 512, "max_blob": 65536, "max_iov": 4 },
  "resources": [
    { "resource_id": "genl:nl80211", "kind": "netlink",
      "selector": { "device_node": "", "socket_family": "AF_NETLINK", "socket_type": "SOCK_RAW", "socket_protocol": "NETLINK_GENERIC", "netlink_family": "nl80211" } }
  ],
  "enums": [
    { "name": "NL80211_IFTYPE", "min_value": 2, "max_value": 3 }
  ],
  "macros": [
    { "name": "NL80211_CMD_NEW_INTERFACE", "definition": "NL80211_CMD_BASE + 100", "numeric": 100 }
  ],
  "types": [
    {
      "type_id": "nl80211_attrs",
      "kind": "nlattr_set",
      "c_type": "nl80211",
      "fixed_size": false,
      "fields": [],
      "attrs": [
        { "name": "IFNAME", "attr_macro": "NL80211_ATTR_IFNAME", "kind": "string", "minlen": 1, "maxlen": 32, "enum_ref": "" },
        { "name": "IFTYPE", "attr_macro": "NL80211_ATTR_IFTYPE", "kind": "u32",    "minlen": 4, "maxlen": 4,  "enum_ref": "NL80211_IFTYPE" }
      ],
      "cmsgs": []
    }
  ],
  "calls": [
    {
      "call_id": "genl:nl80211/NL80211_CMD_NEW_INTERFACE",
      "interface_kind": "netlink",
      "op": { "ioctl_cmd": "", "level": "", "optname": "", "genl_family": "nl80211", "genl_cmd": "NL80211_CMD_NEW_INTERFACE" },
      "resource_ids": ["genl:nl80211"],
      "arg_plan": [
        { "name": "nlmsg", "ctype": "struct nlmsghdr *", "producer": "type", "direction": "in", "type_ref": "nl80211_attrs", "max_len": 4096 }
      ],
      "relations": [],
      "preconditions": { "capabilities": [], "state_hints": [] }
    }
  ]
}
```

"""