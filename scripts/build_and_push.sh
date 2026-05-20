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
COMPOSE_FILE="docker-compose.prod.yml"

log_info "Starting Docker build process using ${COMPOSE_FILE}..."

# Check if user is logged into Docker Hub
log_info "Make sure you are logged into Docker Hub (run 'docker login' if you haven't already)."

# Run the build
log_info "Building all services defined in ${COMPOSE_FILE}..."
docker compose -f "$COMPOSE_FILE" build --pull backend frontend mcp agents nginx

# Run the push
log_info "Pushing all built images to Docker Hub..."
docker compose -f "$COMPOSE_FILE" push

log_success "All production images have been successfully built and pushed!"
