# Ansible Inventory 與變數解析規格

具體主機清單、IP 與連接埠**絕不寫死於 Markdown**。唯一真理源為 [conf/openlab.manifest.yml](../../../conf/openlab.manifest.yml)，搭配探針採集之 `conf/nodes/*.json`，由 [`engine/classifier.py`](../../../engine/classifier.py) 動態編譯。

---

## 1. 多維自動預分類階層

```text
all
├── hosts（由 conf/nodes/*.json 動態編譯）
└── children
    ├── distros       （archlinux, debian, ubuntu, photonos, alpine, rhel, suse）
    ├── subnets       （flat_lan: 192.168.1.0/24；對齊 schema/network.cue）
    ├── capabilities  （docker_hosts, python_hosts）
    ├── dev           （恆常在線控制節點）
    ├── servers       （恆常在線受控伺服器）
    └── desktops      （非恆常在線端點，受 lab-boot-sync 門禁保護）
```

---

## 2. 變數優先級

- **`group_vars/`**：群組共享變數（`all.yml`, `servers.yml`, 各 distro 群組）。
- **`host_vars/`**：主機專屬覆寫（`host_vars/<hostname>.yml`），優先級高於 `group_vars/`。

---

## 3. 來源 IP 鎖定（`from="..."`）

對齊 [schema/network.cue](../../../schema/network.cue)：
- **`push_subnets`**：被管理之目標網段（預設 `["192.168.1.0/24"]`）。
- **`push_source_ips`**：實際允許寫入 `authorized_keys` 之 Runner 發起來源 IP（不等於 `push_subnets`）。
