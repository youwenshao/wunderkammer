export type MediaKind = "yoink" | "x" | "none";

export type Media = {
  kind: MediaKind;
  src: string | null;
  label: string | null;
};

export type Post = {
  id: string;
  title: string;
  kind: string;
  tags: string[];
  relevance: "core" | "borderline";
  author: string;
  postedAt: string;
  postUrl: string;
  externalUrls: string[];
  resourceSlugs: string[];
  summary: string;
  points: string[];
  original: string;
  notes: string;
  yoinkSlugs: string[];
  media: Media;
};

export type TypeStyle = {
  role: string;
  family: string;
  size: number;
  weight: number;
  tracking: number;
  lineHeight: number;
};

export type ResourceKind = "website" | "github";

export type Resource = {
  slug: string;
  title: string;
  host: string;
  urls: string[];
  kind: ResourceKind;
  yoinkStatus: string;
  mentionCount: number;
  mentionIds: string[];
  thumbnail: string | null;
  palette: { role: string; hex: string }[];
  families: string[];
  body: TypeStyle | null;
  display: TypeStyle | null;
  components: { category: string; count: number }[];
  bands: string[];
};

export type Catalogue = {
  generatedAt: string;
  posts: Post[];
  resources: Resource[];
};

export type ViewName = "posts" | "sites";

export type Filters = {
  view: ViewName;
  q: string;
  kind: string;
  tags: string[];
  relevance: string;
  yoink: string;
  sort: string;
  type: string;
  post: string | null;
  site: string | null;
};
