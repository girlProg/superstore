import type { ReactNode } from "react";

export type SkeletonKind = "default" | "home" | "grid" | "product" | "basket";

function Block({ className }: { className: string }) {
  return <span className={`skeleton-block ${className}`} />;
}

function CardSkeleton() {
  return (
    <div className="card-wrap">
      <div className="card">
        <Block className="tile" />
        <Block className="skeleton-price" />
        <Block className="skeleton-line" />
      </div>
    </div>
  );
}

function Cards({ count, as }: { count: number; as: "row" | "grid" }) {
  return (
    <ul className={as}>
      {Array.from({ length: count }, (_, index) => (
        <li key={index}>
          <CardSkeleton />
        </li>
      ))}
    </ul>
  );
}

function HomeSkeleton() {
  return (
    <>
      <nav className="chips">
        {Array.from({ length: 4 }, (_, index) => (
          <Block key={index} className="skeleton-chip" />
        ))}
      </nav>
      {Array.from({ length: 2 }, (_, index) => (
        <div key={index} className="skeleton-section">
          <div className="row-head">
            <Block className="skeleton-heading" />
          </div>
          <Cards count={3} as="row" />
        </div>
      ))}
    </>
  );
}

function GridSkeleton() {
  return <Cards count={6} as="grid" />;
}

function ProductSkeleton() {
  return (
    <>
      <div className="product">
        <Block className="product-photo-skeleton" />
        <Block className="skeleton-title" />
        <Block className="skeleton-price" />
      </div>
      <div className="add-bar">
        <Block className="skeleton-button" />
      </div>
    </>
  );
}

function BasketSkeleton() {
  return (
    <ul className="basket-list">
      {Array.from({ length: 3 }, (_, index) => (
        <li key={index} className="basket-item">
          <Block className="tile" />
          <div className="basket-item-body">
            <Block className="skeleton-line" />
            <Block className="skeleton-price" />
          </div>
        </li>
      ))}
    </ul>
  );
}

function DefaultSkeleton() {
  return (
    <div className="skeleton-default">
      <Block className="skeleton-line" />
      <Block className="skeleton-line" />
    </div>
  );
}

const SKELETONS: Record<SkeletonKind, () => ReactNode> = {
  default: DefaultSkeleton,
  home: HomeSkeleton,
  grid: GridSkeleton,
  product: ProductSkeleton,
  basket: BasketSkeleton,
};

/** The grey shapes a loading screen shows instead of the word "Loading". */
export function Skeleton({ kind }: { kind: SkeletonKind }) {
  const ForKind = SKELETONS[kind];
  return (
    <div aria-hidden="true">
      <ForKind />
    </div>
  );
}
