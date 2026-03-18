#!/bin/bash

# ARM Quickstart Script
# This script sets up the ARM environment and starts the service

set -e

echo "🚀 ARM Quickstart Script"
echo "========================"
echo ""

# Check prerequisites
echo "Checking prerequisites..."

if ! command -v docker &> /dev/null; then
    echo "❌ Docker is not installed. Please install Docker first."
    exit 1
fi

if ! command -v docker-compose &> /dev/null; then
    echo "❌ Docker Compose is not installed. Please install Docker Compose first."
    exit 1
fi

echo "✅ Docker and Docker Compose are installed"
echo ""

# Check for .env file
if [ ! -f .env ]; then
    echo "📝 Creating .env file from template..."
    cp .env.example .env
    echo "⚠️  Please edit .env and add your API keys:"
    echo "   - OPENAI_API_KEY"
    echo "   - ANTHROPIC_API_KEY (optional)"
    echo ""
    read -p "Press Enter after you've updated the .env file..."
fi

# Check if API key is set
if ! grep -q "your-openai-api-key-here" .env 2>/dev/null; then
    echo "✅ API keys configured"
else
    echo "⚠️  Warning: API keys not configured in .env"
    echo "   The service will start but may not work correctly."
    echo ""
fi

# Start services
echo "🐳 Starting ARM services with Docker Compose..."
docker-compose up -d

echo ""
echo "⏳ Waiting for services to be ready..."
sleep 10

# Check health
echo "🏥 Checking service health..."
for i in {1..30}; do
    if curl -s http://localhost:8000/health > /dev/null 2>&1; then
        echo "✅ ARM service is healthy!"
        break
    fi
    if [ $i -eq 30 ]; then
        echo "❌ Service health check failed"
        echo "   Check logs with: docker-compose logs arm"
        exit 1
    fi
    sleep 2
done

echo ""
echo "🎉 ARM is now running!"
echo ""
echo "📍 Service endpoints:"
echo "   API:        http://localhost:8000"
echo "   Docs:       http://localhost:8000/docs"
echo "   Health:     http://localhost:8000/health"
echo "   Prometheus: http://localhost:9090"
echo "   Grafana:    http://localhost:3000 (admin/admin)"
echo ""
echo "🧪 Test the API:"
echo "   curl -X POST http://localhost:8000/verify \\"
echo "     -H 'Content-Type: application/json' \\"
echo "     -d '{\"query\":\"Who discovered penicillin?\",\"response\":\"Alexander Fleming discovered penicillin in 1928.\"}'"
echo ""
echo "📖 See README.md for more examples and documentation"
echo ""
echo "🛑 To stop services: docker-compose down"
echo "📊 View logs: docker-compose logs -f"
