#!/usr/bin/env bash
# Publish a new yatr release to GitHub.
#
# Usage: ./release.sh <version>      e.g. ./release.sh 0.2.0
#
# Bumps the version in pyproject.toml, builds the package, commits,
# tags v<version>, pushes, and creates a GitHub release with the
# built wheel and sdist attached.
#
# Requires: git, python with the `build` package, and the GitHub CLI (gh),
# authenticated via `gh auth login`.

set -euo pipefail

cd "$(dirname "$0")"

die() { echo "error: $*" >&2; exit 1; }

version="${1:-}"
[[ -n "$version" ]] || die "usage: $0 <version>   (e.g. $0 0.2.0)"
[[ "$version" =~ ^[0-9]+\.[0-9]+\.[0-9]+$ ]] || die "version must look like X.Y.Z"
tag="v$version"

command -v gh >/dev/null || die "GitHub CLI (gh) is not installed"
gh auth status >/dev/null 2>&1 || die "gh is not authenticated, run 'gh auth login'"
python -c "import build" 2>/dev/null || die "python package 'build' is missing, run 'pip install build'"

branch="$(git rev-parse --abbrev-ref HEAD)"
[[ "$branch" == "main" ]] || die "releases are made from 'main' (current: $branch)"
[[ -z "$(git status --porcelain)" ]] || die "working tree is not clean, commit or stash first"
git rev-parse -q --verify "refs/tags/$tag" >/dev/null && die "tag $tag already exists"

git fetch --quiet origin main
[[ "$(git rev-parse HEAD)" == "$(git rev-parse origin/main)" ]] \
    || die "local main differs from origin/main, pull or push first"

current="$(sed -n 's/^version = "\(.*\)"/\1/p' pyproject.toml)"
echo "Releasing yatr $current -> $version"
read -r -p "Continue? [y/N] " answer
[[ "$answer" =~ ^[Yy]$ ]] || die "aborted"

# Bump version (skipped if pyproject.toml already has it, e.g. the first release)
if [[ "$current" != "$version" ]]; then
    sed -i.bak "s/^version = \".*\"/version = \"$version\"/" pyproject.toml && rm pyproject.toml.bak
    git add pyproject.toml
    git commit -m "Release $tag"
fi

# Build wheel and sdist
rm -rf dist
python -m build

# Tag and push
git tag -a "$tag" -m "Release $tag"
git push origin main "$tag"

# GitHub release with auto-generated notes and build artifacts
gh release create "$tag" dist/* --title "$tag" --generate-notes

echo "Released $tag"
echo "Install with: pip install git+https://github.com/Lufu251/yatr.git@$tag"
