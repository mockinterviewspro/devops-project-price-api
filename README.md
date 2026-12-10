# price-api: a DevOps project you can build, run and explain

A small Python web service shipped through a full delivery pipeline, all free and on your own laptop:

```
git push ──> GitHub Actions ──> ghcr.io image ──> Git commit (new tag) ──> Argo CD ──> kind cluster
             lint, tests,        tagged with the    in k8s/                 pulls the     2 pods,
             build, scan, push   commit SHA                                 change        rolling update
```

The pipeline never touches the cluster. Its last step is a Git commit; Argo CD, running inside the cluster, pulls it.
Rolling back is a `git revert`.

This repo goes with the Mock Interviews Pro video "How to explain your DevOps project in an interview, and build it yourself".

## What is in here

| Path | What it does |
|---|---|
| `app/main.py` | Flask app: `/api/price?amount=200&coupon=SAVE10`, `/healthz`, `/readyz`, `/version` (shows the commit SHA) |
| `tests/test_main.py` | 10 unit tests (pytest) |
| `Dockerfile` | multi-stage build, slim base, non-root user 10001, commit SHA baked in |
| `.github/workflows/ci.yml` | lint + tests on every PR and push; on main: build, Trivy scan, push to GHCR, commit the new tag |
| `k8s/` | Deployment (2 replicas, probes, maxUnavailable 0), Service, kustomization (holds the image tag) |
| `argocd/application.yaml` | tells Argo CD to keep namespace `lab` equal to `k8s/` on `main` (automated, prune, self-heal) |

## 1. Install the tools (one time)

You need Git, Python 3.12+, Docker Desktop, kind and kubectl. A GitHub account. 8 GB RAM works, 16 GB is comfortable.

Windows (PowerShell):
```powershell
winget install Git.Git
winget install Python.Python.3.13
winget install Docker.DockerDesktop
winget install Kubernetes.kind
winget install Kubernetes.kubectl
```
macOS:
```bash
brew install git python kind kubectl
brew install --cask docker-desktop
```
Start Docker Desktop, open a new terminal, then check:
```bash
docker version
kind version
kubectl version --client
```

Windows note: in Windows PowerShell 5.1, `curl` is an alias for `Invoke-WebRequest`. Type `curl.exe` instead of `curl` in the commands below.

## 2. Run the checks on your laptop

Needs Python 3.12 or newer.
```bash
python -m venv .venv
.venv\Scripts\activate          # macOS/Linux: source .venv/bin/activate
pip install -r requirements-dev.txt
ruff check .
pytest -q                       # 10 passed
```
These are exactly the two commands CI runs.

## 3. Build and run the image by hand

```bash
docker build -t price-api:local .
docker run -d -p 8000:8000 --name price price-api:local
curl localhost:8000/version                                   # {"version":"dev"}
curl -G localhost:8000/api/price -d amount=200 -d coupon=SAVE10
docker images price-api                                       # write down the SIZE
docker rm -f price                                            # stop it (port 8000 is used again later)
```
Want a number for your interview? Change both `FROM` lines to `python:3.13` (the full image), build it with another tag, and compare the sizes.

## 4. Put it on GitHub

1. Create an **empty public** repository on GitHub, for example `price-api`.
2. In `argocd/application.yaml`, set `repoURL` to your repository, e.g. `https://github.com/<you>/price-api.git`.
3. Push:
   ```bash
   git init -b main
   git add .
   git commit -m "price-api: CI + GitOps"
   git remote add origin https://github.com/<you>/price-api.git
   git push -u origin main
   ```
4. Open the **Actions** tab. `test` runs, then `release` builds, scans and pushes the image, and commits
   `deploy: price-api <short sha>` to `main`. Run `git pull` to get that commit locally.
5. Open your profile → **Packages** → `price-api`. If it says **Private**: Package settings → Danger Zone →
   Change visibility → **Public** (GitHub warns this can't be undone). The kind cluster has no password for a private
   package; the other option is an image pull secret.

You never need to edit `k8s/kustomization.yaml` by hand: CI writes the image name and tag there.

## 5. Create the cluster

```bash
kind create cluster --name price-lab
kubectl get nodes                        # price-lab-control-plane   Ready
```

## 6. Install Argo CD and hand it the app

```bash
kubectl create namespace argocd
kubectl apply -n argocd --server-side --force-conflicts -f https://raw.githubusercontent.com/argoproj/argo-cd/stable/manifests/install.yaml
kubectl -n argocd get pods               # wait until all are Running
kubectl apply -f argocd/application.yaml # the last kubectl apply you run for this app
```
Within about 3 minutes (Argo CD checks Git every ~3 minutes) the namespace `lab` appears with two pods:
```bash
kubectl -n lab get pods
kubectl -n lab port-forward svc/price-api 8000     # leave it running, use a second terminal
curl localhost:8000/version              # the commit SHA from your last code change
```

Argo CD dashboard (optional):
```bash
kubectl -n argocd port-forward svc/argocd-server 8080:443
```
Open https://localhost:8080 (accept the self-signed certificate). User `admin`. Password:
```bash
# macOS/Linux
kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}" | base64 -d
```
```powershell
# Windows PowerShell
[Text.Encoding]::UTF8.GetString([Convert]::FromBase64String((kubectl -n argocd get secret argocd-initial-admin-secret -o jsonpath="{.data.password}")))
```
Don't want to wait for the 3-minute poll? Click **Refresh** on the app in the dashboard.

## 7. Ship a change

Change something small, e.g. add `"SAVE50": 50` to `COUPONS` in `app/main.py` and a test for it. Push.
Time it: from `git push` to `/version` showing the new SHA. That is your "push to live" number.

## 8. Break it on purpose, then roll back

1. In `Dockerfile`, change `0.0.0.0:8000` to `0.0.0.0:9000`. Commit (`Listen on port 9000`) and push.
2. CI is green (the unit tests never start the container). The new tag is committed and Argo CD syncs.
3. Watch:
   ```bash
   kubectl -n lab get pods -w        # one new pod stays 0/1 and keeps restarting; the two old pods stay Running
   curl localhost:8000/version       # still the OLD sha: users are still served
   kubectl -n lab rollout status deploy/price-api
   # error: deployment "price-api" exceeded its progress deadline
   ```
   (If your port-forward stopped, start it again.) In Argo CD the app is **Synced** but **Degraded**.
4. Roll back by reverting the bot's deploy commit, not your code commit:
   ```bash
   git pull
   git log --oneline -3
   # f41c2d9 deploy: price-api 9b7e1a3     <- revert this one
   # 9b7e1a3 Listen on port 9000
   # c03aa18 deploy: price-api 52d4f08
   git revert --no-edit f41c2d9
   git push
   ```
   Only `k8s/` changed, so CI does not run and nothing is rebuilt. Argo CD puts the old tag back and the stuck pod
   is removed. Time it.
5. Fix forward: `git revert --no-edit 9b7e1a3` (the port change) and push. CI builds a clean image and deploys it.

Why not `kubectl rollout undo`? With self-heal on, Argo CD would put the bad version straight back, because Git
still says so.

## 9. Make it yours (and give your interview a real "what I'd improve")

- Add a **smoke test** to the release job before the push (it would have caught step 8):
  ```yaml
  - name: Smoke test the container
    run: |
      docker run -d --name smoke -p 8000:8000 "$IMAGE:$GITHUB_SHA"
      for i in $(seq 1 15); do curl -fsS localhost:8000/healthz && exit 0; sleep 1; done
      docker logs smoke; exit 1
  ```
- Add a staging overlay with Kustomize, sign the image with cosign, add Prometheus metrics, or try a canary with
  Argo Rollouts.
- Write your own numbers in a `NOTES.md`: push-to-live time, image size, rollback time.

## Clean up

```bash
kind delete cluster --name price-lab
```

## Notes

- Every GitHub Action in `ci.yml` is pinned to a full commit SHA (with the version in a comment). Tags can be moved;
  a SHA can't. Update them on purpose, e.g. with Dependabot.
- The workflow's default permission is read-only; only the release job gets `contents: write` and `packages: write`.
- Pushes made with the workflow's `GITHUB_TOKEN` do not start new workflow runs, and the `paths` filter ignores
  `k8s/`-only commits, so the deploy commit never loops.
- This is a learning project. Say so in interviews: "a hands-on project I built end to end".
