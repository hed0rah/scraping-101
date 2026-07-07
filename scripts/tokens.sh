#!/usr/bin/env bash
# tokens.sh — set API credentials for scraper-101 tools
#
# usage:
#   source scripts/tokens.sh          # load into current shell
#   source scripts/tokens.sh --check  # verify what's set
#
# store actual values in ~/.scraper-tokens (gitignored, sourced below)
# never commit real values here.

TOKENS_FILE="$HOME/.scraper-tokens"

load_tokens() {
    if [[ -f "$TOKENS_FILE" ]]; then
        # shellcheck source=/dev/null
        source "$TOKENS_FILE"
    fi
}

check_tokens() {
    echo "token status:"
    echo "  OPENVERSE_CLIENT_ID      ${OPENVERSE_CLIENT_ID:+set (${#OPENVERSE_CLIENT_ID} chars)}${OPENVERSE_CLIENT_ID:-NOT SET}"
    echo "  OPENVERSE_CLIENT_SECRET  ${OPENVERSE_CLIENT_SECRET:+set (${#OPENVERSE_CLIENT_SECRET} chars)}${OPENVERSE_CLIENT_SECRET:-NOT SET}"
    # add more services here as they're added
}

init_tokens_file() {
    if [[ -f "$TOKENS_FILE" ]]; then
        echo "$TOKENS_FILE already exists"
        return
    fi
    cat > "$TOKENS_FILE" << 'EOF'
# ~/.scraper-tokens — API credentials, never commit this file
# source this file or add to ~/.bashrc / ~/.zshrc

# Openverse (register: https://api.openverse.org/v1/auth_tokens/register/)
# anonymous: 100 req/hr  |  authenticated: 10,000 req/hr
export OPENVERSE_CLIENT_ID=""
export OPENVERSE_CLIENT_SECRET=""

# add more below as needed:
# export FLICKR_API_KEY=""
# export MAPBOX_TOKEN=""
EOF
    chmod 600 "$TOKENS_FILE"
    echo "created $TOKENS_FILE — fill in your values, then: source scripts/tokens.sh"
}

# --- main ---

if [[ "${BASH_SOURCE[0]}" != "${0}" ]]; then
    # being sourced
    load_tokens
    if [[ "$1" == "--check" ]]; then
        check_tokens
    fi
else
    # being run directly
    case "${1:-}" in
        --init)   init_tokens_file ;;
        --check)  load_tokens; check_tokens ;;
        *)        echo "usage: source scripts/tokens.sh [--check]"
                  echo "       bash scripts/tokens.sh --init"
                  echo "       bash scripts/tokens.sh --check"
                  ;;
    esac
fi
