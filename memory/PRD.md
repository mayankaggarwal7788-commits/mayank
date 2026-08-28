# FarmDirect Product Requirements Document

## Original problem statement
Build FarmDirect for Smart India Hackathon 2026 problem SIH26033: a direct farmer-to-consumer marketplace that reduces intermediaries, improves farmer earnings, keeps consumer prices transparent, and demonstrates marketplace, market intelligence, cart, checkout, tracking, role dashboards, farmer listings, admin monitoring, and social impact. Use the uploaded FarmDirect_DB.xlsx as the initial source of truth. Protect farmer phone numbers from public display.

## Architecture decisions
- React frontend with React Router, CSS design system, Lucide icons, Recharts-ready dashboard patterns, and responsive layouts.
- FastAPI backend under `/api`, using the existing MongoDB environment configuration and typed JSON responses.
- Seed listings and market rates are represented in the API and mirrored as a resilient frontend fallback so the demo remains usable if the API is temporarily unavailable.
- Demo-only role selection uses browser session state; it is intentionally not production authentication.
- Orders and demo role sessions are intentionally simulated and labeled in the product.

## User personas
- Consumer: wants fresh produce, fair prices, a simple basket, and confidence in where food comes from.
- Farmer: wants to list harvests, understand market context, and see earnings activity.
- Admin/judge: wants a fast view of platform health, value transferred, and intermediary reduction.

## Core requirements
- Premium landing page with Shop and Sell calls to action.
- Marketplace seeded from Excel listings with search, category filters, sorting, locations, verified badges, and price signals.
- Product detail pages with quantity selection, farmer context, privacy note, and FarmDirect/mandi/MSP comparison.
- Cart calculations, checkout address, simulated UPI/Card/COD selection, order confirmation, and tracking timeline.
- Demo Consumer, Farmer, and Admin access with role-specific dashboards.
- Farmer add-listing form and market intelligence suggestion area.
- Market Insights page with seed-data disclaimer and comparison table.
- Impact page with traditional vs direct supply-chain visualizer and demo estimates.
- Responsive, accessible interactions with stable data-testid hooks for user-facing flows.

## Implemented

### 2026-06-18
- Replaced starter screen with the complete FarmDirect experience and original organic-earthy startup visual system.
- Added six uploaded Excel listings and six uploaded mandi-rate records, preserving actual extracted values.
- Added API routes for listings, market rates, demo sessions, and simulated orders.
- Added landing, marketplace, product detail, insights, impact, cart, checkout, order tracking, role login, dashboards, and farmer listing flow.
- Added privacy-safe public product/farmer presentation with no phone-number exposure.
- Verified frontend production build, backend compilation, seeded API response, full browser flow, role flows, farmer listing, and 390px mobile layout.

## Prioritized backlog
- P0: Replace demo role selection with server-validated authentication and role-based authorization.
- P0: Persist listings, carts, orders, rates, and farmer verification state in MongoDB collections with proper indexes.
- P1: Add real image upload/storage for farmer listings and admin approval workflow.
- P1: Connect a verified government/mandi data source and retain source timestamps.
- P2: Add real logistics events and notification preferences.

## Next tasks
1. Add persistent MongoDB CRUD for products, orders, and farmer profiles.
2. Add protected contact reveal only after an authorized order/contact interaction.
3. Add admin listing approval and farmer verification controls.
4. Replace simulated payments only when a real payment requirement is approved.