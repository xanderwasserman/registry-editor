# 🗑️ Enabling Tag Deletion & Running Garbage Collection in Docker Registry (registry:2)  
### *Using a Config File Created Inside the Container*

This guide explains how to delete image tags in a Docker Registry (`registry:2`) and how to safely run garbage collection (GC) to free disk space.  
Instead of mounting a config file, we **create the required `config.yml` manually inside the container before running GC**.

This is the simplest method for clusters where you do not want to modify the Deployment.

---

# 1. Exec Into the Registry Container

Run the following to enter your registry pod:
```
kubectl exec -it deploy/docker-registry -- sh
```
You are now inside the registry container shell.

---

# 2. Create the `config.yml` File Inside the Container

Inside the container, create the registry config file used for deletion and garbage collection:
```
cat <<EOF > /tmp/config.yml
version: 0.1
log:
  level: info
storage:
  filesystem:
    rootdirectory: /var/lib/registry
  delete:
    enabled: true
http:
  addr: :5000
EOF
```
This configuration:

- points to your registry storage (`/var/lib/registry`)
- enables deletion of manifests (which deletes tags)
- allows garbage collection to function correctly

---

# 3. Delete Tags
## Using the Registry-Editor Application
After enabling deletion in the config file, you can remove tags by deleting their tags in the `registry-editor` application web page.

## Manually using the Terminal
### Step 1 — Get the digest of a tag
```
curl -I -u <user>:<password> \
  https://registry.<domain>/v2/<repository>/manifests/<tag>
```
Look for the header:
```
Docker-Content-Digest: sha256:<digest>
```
### Step 2 — Delete that digest
```
curl -X DELETE -u <user>:<password> \
  https://registry.<domain>/v2/<repository>/manifests/sha256:<digest>
```
This removes the tag and manifest reference but does **not** reclaim disk space until GC is run.

---

# 4. Run Garbage Collection

With `/tmp/config.yml` created, run GC inside the registry container.

### Optional: Preview changes
```
registry garbage-collect --dry-run /tmp/config.yml
```
### Actual cleanup (this frees disk)
```
registry garbage-collect /tmp/config.yml
```
GC removes all unreferenced layers and reclaims disk space used by deleted images.

---

# 5. (Optional) Remove Leftover Upload Folders

These temporary folders can accumulate and take significant space:
```
rm -rf /var/lib/registry/docker/registry/v2/repositories/*/_uploads
```
---

# 6. Verify Disk Space Has Been Freed

Exit the container, then on the node:
```
df -h
du -sh /mnt/docker-registry-storage
```
You should now see additional available storage.