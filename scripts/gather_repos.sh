#!/bin/bash
for d in src/*/; do
    if [ -d "$d/.git" ]; then
        dir_name=$(basename "$d")
        url=$(git -C "$d" remote get-url origin 2>/dev/null)
        
        # Try to get branch name
        ref=$(git -C "$d" branch --show-current)
        
        if [ -z "$ref" ]; then
            # Try to get tag name
            ref=$(git -C "$d" describe --tags --exact-match 2>/dev/null)
        fi
        
        if [ -z "$ref" ]; then
            # Fallback to commit hash
            ref=$(git -C "$d" rev-parse HEAD)
        fi
        
        echo "$dir_name | $url | $ref"
    fi
done
