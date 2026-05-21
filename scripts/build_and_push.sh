#!/bin/bash
# ==============================================================================
# CourtPay Docker Build and Push Script
# This script builds and pushes the production Docker images to Docker Hub.
# ==============================================================================

set -euo pipefail

# Color codes for output
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[0;33m'
BLUE='\033[0;34m'
NC='\033[0m' # No Color

log_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

log_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

log_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

log_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

# Ensure docker is installed
if ! command -v docker &> /dev/null; then
    log_error "docker command could not be found. Please install Docker."
    exit 1
fi

# Ensure docker compose is available
if ! docker compose version &> /dev/null; then
    log_error "docker compose plugin is not installed or not working."
    exit 1
fi

# Configuration
REGISTRY="congtuong"
PLATFORMS="linux/amd64,linux/arm64"

log_info "Setting up Docker Buildx for multi-platform builds..."
# Create a new builder that supports multi-platform builds if it doesn't exist, and switch to it
if ! docker buildx inspect courtpay-builder &>/dev/null; then
    docker buildx create --name courtpay-builder --use
else
    docker buildx use courtpay-builder
fi
docker buildx inspect --bootstrap

# Check if user is logged into Docker Hub
log_info "Make sure you are logged into Docker Hub (run 'docker login' if you haven't already)."

log_info "Building and pushing multi-platform images (AMD64 & ARM64) to Docker Hub..."

services=("backend" "mcp" "agents" "nginx" "frontend")

for service in "${services[@]}"; do
    log_info "Building and pushing service: $service..."
    docker buildx build \
        --platform "$PLATFORMS" \
        -t "$REGISTRY/courtpay-$service:latest" \
        --push \
        "./$service"
done

log_success "All production multi-platform images have been successfully built and pushed!"
