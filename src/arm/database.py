"""Database models for audit logging."""
from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, func
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship, sessionmaker

from arm.config.settings import settings


class Base(DeclarativeBase):
    """Base class for all models."""

    pass


class VerificationLog(Base):
    """Audit log for verification requests."""

    __tablename__ = "verification_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    query: Mapped[str] = mapped_column(Text, nullable=False)
    original_response: Mapped[str] = mapped_column(Text, nullable=False)
    verified_response: Mapped[str] = mapped_column(Text, nullable=False)
    overall_status: Mapped[str] = mapped_column(String(50), nullable=False)
    overall_confidence: Mapped[float] = mapped_column(Float, nullable=False)
    validation_mode: Mapped[str] = mapped_column(String(50), nullable=False)
    processing_time_ms: Mapped[float] = mapped_column(Float, nullable=False)
    claim_count: Mapped[int] = mapped_column(Integer, default=0)
    flagged_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    claims: Mapped[list["ClaimLog"]] = relationship(
        "ClaimLog", back_populates="verification", cascade="all, delete-orphan"
    )


class ClaimLog(Base):
    """Audit log for individual claims."""

    __tablename__ = "claim_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    verification_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("verification_logs.id"), nullable=False
    )
    claim_text: Mapped[str] = mapped_column(Text, nullable=False)
    claim_type: Mapped[str] = mapped_column(String(50), nullable=False)
    status: Mapped[str] = mapped_column(String(50), nullable=False)
    confidence_score: Mapped[float] = mapped_column(Float, nullable=False)
    semantic_similarity: Mapped[float] = mapped_column(Float, nullable=True)
    entities: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    verification: Mapped["VerificationLog"] = relationship(
        "VerificationLog", back_populates="claims"
    )
    evidence: Mapped[list["EvidenceLog"]] = relationship(
        "EvidenceLog", back_populates="claim", cascade="all, delete-orphan"
    )


class EvidenceLog(Base):
    """Audit log for evidence retrieved."""

    __tablename__ = "evidence_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    claim_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("claim_logs.id"), nullable=False
    )
    source: Mapped[str] = mapped_column(String(100), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False)
    url: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    reliability_score: Mapped[float] = mapped_column(Float, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now()
    )

    # Relationships
    claim: Mapped["ClaimLog"] = relationship("ClaimLog", back_populates="evidence")


class AuditDatabase:
    """Database manager for audit logging."""

    def __init__(self) -> None:
        """Initialize database."""
        self.engine = create_async_engine(
            settings.database.url,
            pool_size=settings.database.pool_size,
            max_overflow=settings.database.max_overflow,
            echo=settings.database.echo,
        )
        self.async_session = sessionmaker(
            self.engine, class_=AsyncSession, expire_on_commit=False
        )

    async def create_tables(self) -> None:
        """Create database tables."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def log_verification(
        self,
        query: str,
        original_response: str,
        verified_response: str,
        overall_status: str,
        overall_confidence: float,
        validation_mode: str,
        processing_time_ms: float,
        claim_count: int,
        flagged_count: int,
    ) -> VerificationLog:
        """Log verification request."""
        async with self.async_session() as session:
            log = VerificationLog(
                query=query[:10000],  # Truncate very long queries
                original_response=original_response[:50000],
                verified_response=verified_response[:50000],
                overall_status=overall_status,
                overall_confidence=overall_confidence,
                validation_mode=validation_mode,
                processing_time_ms=processing_time_ms,
                claim_count=claim_count,
                flagged_count=flagged_count,
            )
            session.add(log)
            await session.commit()
            await session.refresh(log)
            return log

    async def log_claim(
        self,
        verification_id: int,
        claim_text: str,
        claim_type: str,
        status: str,
        confidence_score: float,
        semantic_similarity: Optional[float] = None,
        entities: Optional[list[str]] = None,
    ) -> ClaimLog:
        """Log individual claim."""
        async with self.async_session() as session:
            log = ClaimLog(
                verification_id=verification_id,
                claim_text=claim_text[:10000],
                claim_type=claim_type,
                status=status,
                confidence_score=confidence_score,
                semantic_similarity=semantic_similarity,
                entities=",".join(entities) if entities else None,
            )
            session.add(log)
            await session.commit()
            await session.refresh(log)
            return log

    async def log_evidence(
        self,
        claim_id: int,
        source: str,
        content: str,
        reliability_score: float,
        url: Optional[str] = None,
    ) -> EvidenceLog:
        """Log evidence."""
        async with self.async_session() as session:
            log = EvidenceLog(
                claim_id=claim_id,
                source=source,
                content=content[:50000],
                reliability_score=reliability_score,
                url=url,
            )
            session.add(log)
            await session.commit()
            await session.refresh(log)
            return log

    async def get_recent_verifications(
        self, limit: int = 100
    ) -> list[VerificationLog]:
        """Get recent verification logs."""
        async with self.async_session() as session:
            result = await session.execute(
                VerificationLog.__table__.select()
                .order_by(VerificationLog.created_at.desc())
                .limit(limit)
            )
            return result.fetchall()

    async def get_statistics(self) -> dict:
        """Get verification statistics."""
        async with self.async_session() as session:
            # Total count
            total = await session.execute(
                func.count(VerificationLog.id)
            )
            total = total.scalar()

            # Average confidence
            avg_confidence = await session.execute(
                func.avg(VerificationLog.overall_confidence)
            )
            avg_confidence = avg_confidence.scalar() or 0.0

            # Status distribution
            status_dist = await session.execute(
                func.count(VerificationLog.id).group_by(VerificationLog.overall_status)
            )
            status_distribution = {
                row[0]: row[1] for row in status_dist.fetchall()
            }

            return {
                "total_verifications": total or 0,
                "average_confidence": round(avg_confidence, 3),
                "status_distribution": status_distribution,
            }

    async def close(self) -> None:
        """Close database connection."""
        await self.engine.dispose()


# Global database instance
_db: Optional[AuditDatabase] = None


def get_audit_database() -> AuditDatabase:
    """Get or create audit database instance."""
    global _db
    if _db is None:
        _db = AuditDatabase()
    return _db
