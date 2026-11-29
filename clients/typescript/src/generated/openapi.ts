// SPDX-FileCopyrightText: BoxRouter, Inc.
// SPDX-License-Identifier: Apache-2.0
// This file is generated from openapi.yaml: run `npm run generate`, never edit it.

export type ClientOptions = {
    baseUrl: `${string}://{base_url}` | (string & {});
};

/**
 * An RFC 3339 time in UTC with a `Z` suffix.
 */
export type Timestamp = string;

/**
 * An amount or quantity as a decimal string, such as `0.000014`; never a JSON number.
 */
export type Decimal = string;

/**
 * At most 32 entries. A key is 1 to 63 bytes from `A-Z a-z 0-9 _ . / -`; a value is 0 to 255 bytes of UTF-8. Labels carry no meaning for the provider and never change what a sandbox may do.
 */
export type Labels = {
    [key: string]: string;
};

/**
 * Environment variables. Names and values together are at most 65536 bytes of UTF-8.
 */
export type Env = {
    [key: string]: string;
};

/**
 * The name of an operating-system user in the sandbox.
 */
export type UserName = string;

/**
 * An absolute path of at most 4096 bytes, with no NUL byte and no component over 255 bytes. It names a path in the filesystem that commands see.
 */
export type FilePath = string;

/**
 * A TCP port inside the sandbox.
 */
export type Port = number;

/**
 * What is charged: CPU, memory, disk, GPUs, a whole fixed-size machine, each sandbox created, traffic out of the sandbox, stored snapshots, persistent volumes, each start or resume, API requests, or a recurring fee for an enabled feature.
 */
export type PriceItem = 'cpu' | 'memory' | 'disk' | 'gpu' | 'machine' | 'create' | 'egress' | 'snapshot' | 'volume' | 'start' | 'request' | 'feature' | (string & {});

/**
 * The unit as the provider states it. A month is 730 hours. `each` is one item, once; `month` is one item per month (a recurring fee, for example the `feature` item). GiB is 2^30 bytes and GB is 10^9 bytes; a provider that says "GB" but bills binary gigabytes writes `gib`. A `core` is a physical core.
 */
export type PriceUnit = 'vcpu_second' | 'vcpu_hour' | 'vcpu_month' | 'core_second' | 'core_hour' | 'gib_second' | 'gib_hour' | 'gib_month' | 'gb_second' | 'gb_hour' | 'gb_month' | 'gpu_second' | 'gpu_hour' | 'machine_second' | 'machine_hour' | 'gib' | 'gb' | 'each' | 'month' | (string & {});

/**
 * The body `{}`.
 */
export type EmptyObject = {
    [key: string]: never;
};

export type Error = {
    /**
     * Authoritative; the HTTP status only mirrors it. `x-sps-errors` under `components` gives each code's status and fault.
     */
    code: 'invalid_request' | 'unauthenticated' | 'forbidden' | 'not_found' | 'conflict' | 'too_large' | 'unsupported' | 'quota_exceeded' | 'rate_limited' | 'unavailable' | 'timeout' | 'provider_error' | (string & {});
    /**
     * For people. It holds no credential and no response body from another system.
     */
    message: string;
    /**
     * `failed`: the operation had no effect. `unknown`: it may have taken effect. Caller-fault codes have outcome `failed`, except `invalid_request` for a streamed file upload whose body size differs from its declared size; some or all bytes may have been written.
     */
    outcome: 'failed' | 'unknown' | (string & {});
    /**
     * Set when retrying later can work; the same value goes in a `Retry-After` header.
     */
    retry_after_seconds?: number | null;
    /**
     * The 1-based Dockerfile instruction whose own command failed, so the customer's build is at fault and another provider would fail the same way. Set on `image.prepare` errors and in `PreparedImage.error`.
     */
    failed_step?: number;
    /**
     * The request field at fault, for example `image`. On a `create` that answers `provider_error`, `image` means that the prepared image never booted.
     */
    field?: string;
    /**
     * A finer reason under `code`, such as `no_eligible_route`. It never changes what `code`, `outcome` or the HTTP status mean; a consumer that does not know it reads `code`.
     */
    detail_code?: string;
    /**
     * The provider's id for the request, as the `Request-Id` header carries it.
     */
    request_id?: string;
    /**
     * What the caller can change, for people; no credential and no response body of another system.
     */
    fix?: string;
    /**
     * A link to the document that explains the failure.
     */
    doc_url?: string;
    /**
     * The router's record of the operation, for reconciling an `unknown` outcome.
     */
    operation_id?: string;
    /**
     * Facts for programs about this failure, keyed as the provider documents them for its `detail_code`. They never change what `code`, `outcome` or the HTTP status mean; a consumer that does not know a key ignores it.
     */
    details?: {
        [key: string]: unknown;
    };
};

/**
 * The body of every error response.
 */
export type ErrorResponse = {
    error: Error;
};

/**
 * One size in discovery's `resources.sizes` that a price can name.
 */
export type Size = {
    /**
     * Virtual CPUs.
     */
    cpu: number;
    /**
     * Memory in MiB.
     */
    memory_mib: number;
    [key: string]: unknown | number | number;
};

/**
 * One priced item of a class. The four required fields are enough to publish a price list; the rest state the rules that real price lists have. An item that a class does not list has an unknown price, never a zero price. A field that a reader does not define may change what the price charges, so the reader leaves out the whole price (rule `provider-api/unknown-words-left-out`); a provider's own field has the `x-<provider_id>-` prefix (section 2).
 */
export type Price = unknown & {
    item: PriceItem;
    /**
     * The price of one `unit` in US dollars. `"0"` is allowed only together with `included` true.
     */
    price_usd: Decimal;
    unit: PriceUnit;
    /**
     * What is measured: the reserved capacity, the actual use, the larger of the two, a fixed machine size, or a count of events.
     */
    basis: 'allocated' | 'used' | 'max_allocated_used' | 'fixed' | 'count' | (string & {});
    /**
     * The item is included in the price of something else, or free. Requires `price_usd` `"0"`.
     */
    included?: boolean;
    /**
     * The sandbox states in which a time-based item accrues. When absent, the item accrues while running and other states are unknown.
     */
    states?: Array<'running' | 'paused' | 'stopped' | (string & {})>;
    /**
     * Time is billed in whole increments of this many seconds, rounded up.
     */
    increment_seconds?: number;
    /**
     * The least time billed per sandbox.
     */
    minimum_seconds?: number;
    /**
     * The smallest quantity billed, in the unit's quantity (for example `0.125` cores).
     */
    minimum_quantity?: Decimal;
    /**
     * A quantity included before this price applies.
     */
    allowance?: {
        quantity: Decimal;
        period: 'month' | 'sandbox' | (string & {});
        scope: 'account' | 'sandbox' | (string & {});
        [key: string]: unknown | Decimal | 'month' | 'sandbox' | 'account' | 'sandbox' | (string & {});
    };
    /**
     * Only for this size (item `machine`).
     */
    size?: Size;
    /**
     * Only in this region.
     */
    region?: string;
    /**
     * Only for this GPU model id.
     */
    gpu_model?: string;
    /**
     * Only for this named variant of the class, such as `preemptible`.
     */
    variant?: string;
    [key: string]: unknown | PriceItem | Decimal | PriceUnit | 'allocated' | 'used' | 'max_allocated_used' | 'fixed' | 'count' | boolean | Array<'running' | 'paused' | 'stopped' | (string & {})> | number | {
        quantity: Decimal;
        period: 'month' | 'sandbox' | (string & {});
        scope: 'account' | 'sandbox' | (string & {});
        [key: string]: unknown | Decimal | 'month' | 'sandbox' | 'account' | 'sandbox' | (string & {});
    } | Size | string | undefined | (string & {});
};

/**
 * One of the provider's ready-made images.
 */
export type Image = {
    /**
     * The image id that `create` and the Sandbox object use.
     */
    id: string;
    /**
     * True for the one image that a create without an image gets.
     */
    default: boolean;
    description: string;
    [key: string]: unknown | string | boolean | string;
};

/**
 * The provider's limits. Each value except `cost_final_within_seconds`, `account_cost_window_seconds` and `cost_batch_max` is at least its floor, which every conforming provider meets. Those three are the provider's own statements, and stating one offers `cost`, `account.cost` or `cost.batch`.
 */
export type Limits = {
    /**
     * Largest file that `files.read` and `files.write` accept.
     */
    file_bytes: number;
    /**
     * Largest `timeout_ms` that `run` accepts.
     */
    run_timeout_ms: number;
    /**
     * Largest `output_limit_bytes` for `run`, per stream.
     */
    output_bytes: number;
    /**
     * Longest `wait_ms` that `process.output` honors.
     */
    wait_ms: number;
    /**
     * Output kept per stream of a process, newest first.
     */
    process_output_bytes: number;
    /**
     * How long a process's record and output stay readable after it exits.
     */
    process_retention_seconds: number;
    /**
     * Largest page that `list` returns.
     */
    list_limit: number;
    /**
     * Offers `cost`. The provider makes a sandbox's `cost` `final` within this many seconds after the sandbox ends. The spec sets no ceiling. Required when `spec_version` is 1.1 or later.
     */
    cost_final_within_seconds?: number;
    /**
     * Largest build context (the tar archive) that `image_prepare` accepts. Stated by a provider that lists the image operations; at least 512 MiB. Required when `spec_version` is 1.2 or later.
     */
    image_context_bytes?: number;
    /**
     * Offers `account.cost`. The longest window, in seconds, that `account.cost` answers. The spec sets no ceiling.
     */
    account_cost_window_seconds?: number;
    /**
     * Offers `cost.batch`. The most sandbox ids one `cost.batch` call takes. The spec sets no ceiling. A provider that states it also states `cost_final_within_seconds`.
     */
    cost_batch_max?: number;
    /**
     * The largest OCI image layout, in bytes, that a class listing `image.prepare.oci_layout` accepts in the `context` part. Required when a class lists it.
     */
    image_layout_bytes?: number;
    /**
     * The most prepared images and snapshots, counted together, that the provider documents for its default plan. Display only: a consumer never enforces it, never evicts on it and never treats it as a ceiling. The account's own figure is `stored_artifacts.limit` of `account.capacity`.
     */
    stored_artifacts_documented?: number;
    [key: string]: unknown | number | number | number | number | number | number | number | number | number | number | undefined;
};

export type ProviderInfo = {
    /**
     * The stable provider id; the same id the adapter's `provider_id` uses.
     */
    id: string;
    /**
     * The display name.
     */
    name: string;
    /**
     * A link to the provider's documentation.
     */
    docs_url?: string;
    [key: string]: unknown | string | string | string | undefined;
};

/**
 * A wholesale different kind of sandbox, such as a container or a microVM. A declaration's `evidence` and `verified` fields are left out: proof comes from the tester's report, not from the provider's own document.
 */
export type SandboxClass = {
    /**
     * `default` for the main class; `create` names a class by this id.
     */
    id: string;
    /**
     * The display name.
     */
    name: string;
    /**
     * The operating system that a sandbox of this class runs. 1.x defines only `linux`, which is also what a class that leaves the field out runs. A reader leaves out a class that names a value it does not define, before it checks or reads anything else in the class (rule `provider-api/other-systems-left-out`), so a later minor can add another system without changing what any consumer does with the classes it reads.
     */
    os?: string;
    /**
     * True means a router serves this class: its facts are the union of the routes behind it, each claim holds on its own, and provider-api.md section 27 applies. False (the default) means one provider serves it.
     */
    routed?: boolean;
    /**
     * False means do not create new sandboxes in this class now; existing sandboxes keep working.
     */
    ready: boolean;
    /**
     * Regions that refuse new sandboxes now.
     */
    unavailable_regions?: Array<string>;
    /**
     * Regions, located-in countries, sizes, default size, disk, arch, maximum lifetime and the other SPS resource facts.
     */
    resources: DeclarationResources;
    /**
     * How the provider ends a sandbox when its lifetime runs out.
     */
    lifetime_timer: DeclarationLifetimeTimer;
    /**
     * Who ends a sandbox in this class when its lifetime runs out. `provider` (the default) means the provider does, and the rule `provider-api/lifetime-enforced` applies. `router` means the caller, the router, ends it through its lease and sweeper; the provider still honours `destroy`, and the tester does not check the lifetime timer.
     */
    lifetime_enforced_by?: 'provider' | 'router' | (string & {});
    /**
     * True means that a command (`run`, `process.start`) and a session transition (`pause`, `resume`, `stop`) on one sandbox of this class must not overlap: the caller records a command's outcome before it sends the next transition, and a transition's before the next command. False (the default) means the provider serves them concurrently. The provider is not asked to refuse an overlap.
     */
    ordered_sessions?: boolean;
    /**
     * True means that the memory total a sandbox of this class reports about itself (what its own tools read) is not the memory the sandbox can use, as when a sandbox runtime shows the host's total, so the caller does not take a total from the sandbox. False (the default) means the total is the sandbox's own. The tester does not check it.
     */
    memory_totals_untrusted?: boolean;
    /**
     * The optional sections claimed, with their variants and knob values. A claim alone turns on nothing.
     */
    gates?: DeclarationGates;
    /**
     * Optional operations that no SPS gate covers. `files.list`, `files.mkdir`, `files.remove` and `files.exists` are listed all four or none, and so are the image operations `image.prepare`, `image.get`, `image.list` and `image.delete` (the class also claims `custom_images` knob `prepared`). `run.base64` says that `run` accepts `output: base64`, and `labels.update`, `cost.capture` and `account.capacity` each stand alone (they are not part of either group), and so does `resume.lifetime` (`resume` takes `lifetime_seconds` and arms that lifetime in the same call; it needs the `pause_resume` section). Two more need `image.prepare`: `image.cost` (`GET /v1/images/{id}/cost`) and `image.prepare.oci_layout` (an OCI image arrives as an image-layout tar in the `context` part, and the provider states `limits.image_layout_bytes`). They turn on when the tester passes them.
     */
    operations?: unknown;
    /**
     * The ready-made images. Exactly one has `default` true, and it meets the baseline.
     */
    images: Array<Image>;
    /**
     * The list prices of this class. A provider may state none: an empty list states no prices, which is not a price of zero and is not an error.
     */
    prices: Array<Price>;
    /**
     * What a prepared image of this class is tied to: a size (`cpu_min`, `memory_min_mib`, `disk_min_mib`), a `region` or a `kernel`. Present only when `operations` lists `image.prepare`; absent or empty means that the image fits any size. A `PreparedImage.resources` object holds exactly these fields and no other.
     */
    image_binds?: Array<'cpu_min' | 'memory_min_mib' | 'disk_min_mib' | 'region' | 'kernel' | (string & {})>;
    /**
     * Who keeps the labels of a prepared image. `provider` (the default) means the provider does, and the rules `provider-api/image-prepare` and `provider-api/image-list` apply. `router` means the provider has nowhere to store them: it accepts `labels` on `image.prepare`, returns `{}` from `image.get` and `image.list`, ignores a `label` filter, and the caller, the router, keeps the labels itself. It means something only when `operations` lists `image.prepare`.
     */
    image_labels_kept_by?: 'provider' | 'router' | (string & {});
    /**
     * Who keeps the labels of a snapshot, as `image_labels_kept_by` does for images. With `router` the provider also answers `snapshot.list` only for a given `sandbox_id`. It means something only when the class claims `snapshots`.
     */
    snapshot_labels_kept_by?: 'provider' | 'router' | (string & {});
    /**
     * Whether the class's provider reports what a snapshot costs. `offered` (the default) means `snapshot.cost` answers and the rule `provider-api/snapshot-cost` applies. `unavailable` means the provider has no record from which to state a snapshot's cost, answers `snapshot.cost` with `unsupported`, and still offers `cost` for sandboxes. It means something only when the class claims `snapshots`.
     */
    snapshot_cost?: 'offered' | 'unavailable' | (string & {});
    /**
     * Whether `image.delete` is accepted while a sandbox made from the image exists. `accepted` (the default) applies the rule `provider-api/image-delete`. `conflict` means the provider cannot remove an image that a sandbox still runs from: it answers `conflict` until those sandboxes have ended, and the delete is then accepted. It means something only when `operations` lists `image.prepare`.
     */
    image_delete_in_use?: 'accepted' | 'conflict' | (string & {});
    [key: string]: unknown | string | string | boolean | Array<string> | DeclarationResources | DeclarationLifetimeTimer | 'provider' | 'router' | DeclarationGates | unknown | Array<Image> | Array<Price> | Array<'cpu_min' | 'memory_min_mib' | 'disk_min_mib' | 'region' | 'kernel' | (string & {})> | 'provider' | 'router' | 'provider' | 'router' | 'offered' | 'unavailable' | 'accepted' | 'conflict' | undefined | (string & {});
};

/**
 * What this account can create, and the list prices. Two accounts may see different classes, regions and sizes; a plan or discount on an account never changes a price.
 */
export type Discovery = unknown & {
    /**
     * The newest 1.x minor that this provider implements.
     */
    spec_version: string;
    provider: ProviderInfo;
    limits: Limits;
    /**
     * The sandbox classes that this account can use.
     */
    classes: Array<unknown>;
    [key: string]: unknown | string | ProviderInfo | Limits | Array<unknown>;
};

/**
 * What the provider allocated.
 */
export type SandboxSize = {
    /**
     * Virtual CPUs that the provider allocated.
     */
    cpu: number;
    /**
     * Memory in MiB that the provider allocated.
     */
    memory_mib: number;
    /**
     * Disk in MiB, or null when the provider does not know it.
     */
    disk_mib: number | null;
};

/**
 * The body without `sandbox_class`, `env` and `labels` is an SPS request. The provider picks the first size in its `resources.sizes` that meets every floor, or `default_size` when the request has no floors. If no size, region, image, class or section meets the request it answers `unsupported` and creates nothing.
 */
export type CreateRequest = unknown & {
    /**
     * A class id from discovery.
     */
    sandbox_class?: string;
    /**
     * Floors and pins: `cpu_min`, `memory_min_mib`, `disk_min_mib`, `region`, `arch` and the other SPS asks.
     */
    resources?: RequestResources;
    /**
     * The optional sections this sandbox needs, with knob values and settings.
     */
    requirements?: RequestRequirements;
    /**
     * A custom image (needs the `custom_images` section). Absent means the class's default image.
     */
    image?: RequestImage;
    /**
     * How long the sandbox may run. The provider ends it in the `at_end` state no later than this many seconds after `create` returns, even if the consumer has gone away. Null asks for no lifetime; a provider that cannot run a sandbox without one answers `unsupported`.
     */
    lifetime_seconds?: number | null;
    /**
     * The state the lifetime ends in. `paused` needs the `pause_resume` section.
     */
    at_end?: 'destroyed' | 'paused' | (string & {});
    /**
     * Environment variables for every command and process in the sandbox.
     */
    env?: Env;
    /**
     * Labels, returned exactly by `get` and `list`.
     */
    labels?: Labels;
    /**
     * Restore: start the new sandbox from this snapshot (needs the `snapshots` section). `image` must be absent or null. The labels of the saved sandbox are not copied.
     */
    snapshot?: string;
    /**
     * Credentials that the provider adds to the sandbox's outgoing requests without code in the sandbox being able to read them (needs the `hidden_secrets` section: `requirements` names it, or the request is `invalid_request`). Write-only: no response, log line or error body carries a `value`, and a provider **must not** return one. Code in the sandbox sees only each `placeholder`.
     */
    secrets?: Array<Secret>;
    /**
     * Routing preferences, only for a class with `routed: true` (provider-api.md section 27). A class that is not routed refuses them with `unsupported`. They never relax `resources`, `requirements` or `image`.
     */
    preferences?: Preferences;
    /**
     * Only for a routed class (section 27), on a route that the router charges to the caller's prepaid balance. `lifetime` (the default): the router holds the cost of all of `lifetime_seconds` at create. `renewed`: it holds the cost one step at a time and ends the sandbox in its `at_end` state when it cannot hold the next step; `ends_at` is then the end of the current step. `lifetime_seconds: null` on such a route needs `renewed`.
     */
    prepaid_hold?: 'lifetime' | 'renewed' | (string & {});
    /**
     * Only for a routed class, and only with an `image` `{private_oci}`, which then needs it: the login for that image's registry. Write-only: never returned or logged, kept only while the router makes the image available on the route it chooses, and not part of the body that `Idempotency-Key` compares.
     */
    registry_credentials?: RegistryCredentials;
    /**
     * Only for a routed class, and only with an `image` `{dockerfile}`: a build context (a tar archive) that the caller stored with the router beforehand, outside this API. `COPY` and `ADD` read its files.
     */
    build_context_id?: string;
    /**
     * Only for a routed class: environment variables whose values are secrets that the caller saved with the router, outside this API, by name. Each value is set as `env` sets one, counts toward the `Env` size limit, and is never returned or logged. A variable may not be named in both `env` and `env_from_secrets`.
     */
    env_from_secrets?: {
        [key: string]: {
            secret_name: string;
        };
    };
    router_volume?: RouterVolume;
};

/**
 * How a router chooses the routes of a `create` on a routed class. Every field is optional; an empty object asks for the router's default behaviour.
 */
export type Preferences = unknown & {
    /**
     * Providers to try first, in this order; providers not listed stay candidates after them.
     */
    order?: Array<string>;
    /**
     * The only providers that may serve the sandbox, in this order unless `order` reorders them.
     */
    only?: Array<string>;
    /**
     * Providers that never serve the sandbox, even when `only` or `order` names them.
     */
    ignore?: Array<string>;
    /**
     * How the router ranks routes within a provider: `price`, the lowest list price first; `time`, the shortest time by the router's own published measure first.
     */
    sort?: 'price' | 'time' | (string & {});
    /**
     * Whether the router may try the next route after a route refused before any sandbox existed. False stops after the first route it tries.
     */
    allow_fallbacks?: boolean;
    /**
     * `deny` admits only routes whose provider neither trains on nor retains the sandbox's data.
     */
    data_collection?: 'allow' | 'deny' | (string & {});
    /**
     * True admits only routes whose provider retains no sandbox data.
     */
    zdr?: boolean;
    /**
     * One route, by the id that `match` gives it (`MatchedRoute.route`): the router uses only that route, and fallback never moves to another.
     */
    route?: string;
    /**
     * One provider account that the caller connected to the router, by the router's id for it (`MatchedRoute.account`): the router uses only routes on that account. It implies `supply: own_account`.
     */
    account?: string;
    /**
     * Whose provider account serves the sandbox. `own_account`: an account that the caller connected to the router, and the provider bills the caller. `router_account`: the router's own account, and the router bills the caller (section 27, `provider-api/routed-cost`).
     */
    supply?: 'own_account' | 'router_account' | (string & {});
    /**
     * What the router itself keeps of the sandbox's content: environment values, labels, command output and file bytes. `ordinary`: what the router's published retention allows. `transient`: nothing beyond the request that carries it; a request that the router cannot serve that way is `unsupported`. It does not choose a provider's retention; `data_collection` and `zdr` do.
     */
    router_content_retention?: 'ordinary' | 'transient' | (string & {});
};

/**
 * Registry credentials. Write-only. `ImageRequest`'s `private_oci` source takes this schema too (its `credentials` becomes `$ref: RegistryCredentials`, the same shape as before).
 */
export type RegistryCredentials = {
    username: string;
    password: string;
};

/**
 * Only for a routed class: a volume that the router keeps (made with the router beforehand, outside this API), whose files are at `path` before `create` returns. It is not the `volumes` section, which names a provider's own volume and pins that provider.
 */
export type RouterVolume = {
    /**
     * The router's id for the volume.
     */
    id: string;
    /**
     * The absolute folder where the volume's files appear. A path that the router does not allow, such as `/` or a system folder, is `invalid_request`.
     */
    path?: string;
    /**
     * The saved checkpoint to start from. Absent means the latest one (the head).
     */
    checkpoint?: number;
    /**
     * `write`: the volume's one writer; its files are saved as the new head when the sandbox is destroyed, unless `destroy` carries `discard_unsaved`. `read`: the checkpoint's files, read-only; nothing is saved. `shared`: the head beside its writer; nothing is saved when the sandbox is destroyed. `branch`: the checkpoint's files, writable; writes never move the head, and only an explicit save outside this API keeps them.
     */
    access?: 'write' | 'read' | 'shared' | 'branch' | (string & {});
};

export type NearestChange = {
    /**
     * The request fields to change: each key is a dotted path in the request, such as `resources.memory_min_mib` or `preferences.supply`, and each value is its new value; null removes the field.
     */
    change: {
        [key: string]: unknown;
    };
    /**
     * The routes that `match` lists once the change is applied.
     */
    routes: Array<RouteName>;
};

export type RouteName = {
    /**
     * The `ProviderInfo.id` of the provider.
     */
    provider: string;
    /**
     * The class id on that provider.
     */
    class: string;
};

export type ExclusionCheck = {
    /**
     * The check that failed, in the router's own words.
     */
    reason: string;
    /**
     * The request fields at fault, as dotted paths such as `resources.memory_min_mib` or `requirements.previews.ports`; two or more for a conflict between fields.
     */
    fields?: Array<string>;
    /**
     * What the request asked, in the request's own form.
     */
    asked?: unknown;
    /**
     * What the route offers, in the request's form.
     */
    offered?: unknown;
    /**
     * The failure, for people.
     */
    explanation?: string;
    /**
     * What the caller can change for this route, for people; no credential.
     */
    fix?: string;
};

export type MatchedRoute = {
    /**
     * The `ProviderInfo.id` of the provider behind the route.
     */
    provider: string;
    /**
     * The class id on that provider.
     */
    class: string;
    /**
     * The region the route places the sandbox in, or null when the router does not say.
     */
    region: string | null;
    /**
     * The router's id for this route, which `preferences.route` takes.
     */
    route?: string;
    /**
     * The router's id for the caller's own provider account that the route uses, which `preferences.account` takes; null for a route on the router's own account.
     */
    account?: string | null;
    /**
     * As `preferences.supply`.
     */
    supply?: 'own_account' | 'router_account' | (string & {});
    /**
     * The size that the route would allocate for this request.
     */
    size?: SandboxSize;
    /**
     * The lifetime that `create` would arm on this route: with `prepaid_hold: renewed`, the first step. Null: no lifetime.
     */
    lifetime_seconds?: number | null;
    /**
     * The longest that a sandbox may run on this route for this caller; null when the route states no limit.
     */
    max_lifetime_seconds?: number | null;
    /**
     * Why the route has its place in `routes`, in the router's own words, such as `lowest_price` or `explicit_order`. A consumer that does not know the value reads `explanation`.
     */
    reason?: string;
    /**
     * `reason`, for people.
     */
    explanation?: string;
    /**
     * What one hour at `size` costs the caller: on a `router_account` route, the amount `cost` would state under `provider-api/routed-cost`; on an `own_account` route, the provider's list price, which the provider bills. Null when it is not known. A quote, not a bill.
     */
    hourly_price_usd?: Decimal | null;
    /**
     * What `hourly_price_usd` prices, or why it is null.
     */
    price_basis?: string;
};

export type ExcludedRoute = {
    /**
     * The `ProviderInfo.id` of the provider behind the route.
     */
    provider: string;
    /**
     * The class id on that provider.
     */
    class: string;
    /**
     * Why the request ruled the route out.
     */
    reasons: Array<string>;
    /**
     * As `MatchedRoute.route`.
     */
    route?: string;
    /**
     * As `MatchedRoute.account`.
     */
    account?: string | null;
    /**
     * The checks that the route failed, in the order the router made them; `reasons` lists their `reason` values.
     */
    checks?: Array<ExclusionCheck>;
};

/**
 * What `create` with the same body would use, in the order it would try them, and why the other routes were ruled out. It creates, reserves and records nothing. A request that no route meets is a 200 with empty `routes`. A provider that is not a router answers `unsupported`.
 */
export type MatchResult = {
    routes: Array<MatchedRoute>;
    excluded: Array<ExcludedRoute>;
    /**
     * The smallest changes to the request that would admit a route, fewest changed fields first and then most routes gained. Absent or empty when the router proposes none.
     */
    nearest?: Array<NearestChange>;
};

/**
 * One write-only credential of a create.
 */
export type Secret = {
    /**
     * The text that code in the sandbox sees and may put where the credential belongs.
     */
    placeholder: string;
    /**
     * The credential. Write-only: it is never returned, logged or put in an error.
     */
    value: string;
    /**
     * The host names whose requests receive the credential, in the syntax of the `inject_into` setting. The provider adds the credential to requests for these hosts and no others.
     */
    hosts: Array<string>;
    /**
     * The request headers that carry the credential (needs the `header_templates` knob; `hosts` are then exact host names). Each is set to `prefix`, then the value, then `suffix`. Absent: the provider's default way of carrying it.
     */
    headers?: Array<{
        /**
         * An HTTP header name.
         */
        name: string;
        /**
         * Text before the value.
         */
        prefix?: string;
        /**
         * Text after the value.
         */
        suffix?: string;
    }>;
};

/**
 * One time that the provider reports about a sandbox, under its own field name.
 */
export type ProviderTime = {
    /**
     * What the time is.
     */
    kind: 'created' | 'started' | 'ready' | 'paused' | 'resumed' | 'stopped' | 'ended' | 'deadline' | 'billed_start' | 'billed_end' | 'requested' | 'stop_requested' | 'updated' | 'checkpointed' | (string & {});
    at: Timestamp;
    /**
     * The provider's own name for the field that held the time.
     */
    source: string;
};

/**
 * Returned by `create`, `get`, `list`, `pause`, `resume` and `lifetime.extend`.
 */
export type Sandbox = {
    /**
     * The sandbox id. It names one sandbox for as long as the provider keeps any record of it.
     */
    id: string;
    /**
     * Its class.
     */
    sandbox_class: string;
    /**
     * The SPS sandbox states.
     */
    state: 'running' | 'paused' | 'stopped' | 'destroyed' | (string & {});
    size: SandboxSize;
    /**
     * The region it runs in, when the provider knows it.
     */
    region: string | null;
    /**
     * The image id from discovery, or null for a custom image.
     */
    image: string | null;
    labels: Labels;
    created_at: Timestamp;
    /**
     * When the lifetime timer will end it. null: not stated by this answer; read it with get. In get's own answer, null means the sandbox has no lifetime.
     */
    ends_at: Timestamp | null;
    /**
     * The state the timer ends it in; null with no lifetime.
     */
    at_end: 'destroyed' | 'paused' | (string & {});
    /**
     * Times that the provider's own records state for the sandbox, each under the provider's own field name. A cost read places the provider's bill against them. `get` returns them when the provider keeps any; `list` may omit them. Absent means that the provider reports none.
     */
    times?: Array<ProviderTime>;
};

export type SandboxPage = {
    sandboxes: Array<Sandbox>;
    /**
     * Opaque. Null means that this page is the last one.
     */
    next_cursor: string | null;
};

export type Cost = unknown & {
    /**
     * The sandbox. Absent only for an image's cost, which sets `image_id` instead.
     */
    sandbox_id?: string;
    /**
     * `final` means that the figures will not change: a `final` cost has no open line, and has a `total_usd` unless its `source` is `usage`.
     */
    status: 'accruing' | 'final' | (string & {});
    /**
     * The sum of the line amounts, in US dollars at the provider's published list price when the usage happened, before any plan, free tier, trial, credit or discount. Null only while the status is `accruing` and nothing is metered yet; `"0"` is a true zero. Always null when `source` is `usage`: the provider states no amount.
     */
    total_usd: Decimal | null;
    /**
     * `reported`: the provider's own records state the amounts, at list price. `calculated`: each quantity comes from the provider's own usage records and is multiplied by the provider's published price. A source that states net amounts is turned into list amounts from its quantities and is then `calculated`. `usage`: each line states a quantity and a unit from the provider's own usage records and no amount (`amount_usd` null, `total_usd` null); the consumer prices the quantities. `calculated` stays valid.
     */
    source: 'reported' | 'calculated' | 'usage' | (string & {});
    /**
     * Empty while the status is `accruing` and nothing is metered yet.
     */
    lines: Array<CostLine>;
    /**
     * The time up to which these figures count usage. It may be earlier than the time of the read, for records that lag.
     */
    as_of: Timestamp;
    /**
     * Set by `snapshot_cost` only: the snapshot whose own charges these are. `sandbox_id` is then the saved sandbox.
     */
    snapshot_id?: string;
    /**
     * Set by `image_cost` only: the prepared image whose preparation these charges are. There is no `sandbox_id`.
     */
    image_id?: string;
};

/**
 * What the account may still do, as one read. A null field means unknown; it is never a zero or a guess.
 */
export type AccountCapacity = {
    /**
     * The time that these figures describe.
     */
    as_of: Timestamp;
    /**
     * How many sandbox starts each limited window allows. Empty when the provider limits no starts.
     */
    starts: Array<StartWindow>;
    /**
     * Whether the account may start a sandbox now. Null when unknown.
     */
    can_start: boolean | null;
    /**
     * Whether starts beyond a window's limit are allowed and charged. Null when unknown.
     */
    paid_overage_enabled: boolean | null;
    /**
     * The account's running sandboxes against its cap. Null when unknown.
     */
    concurrency: Concurrency | null;
    /**
     * The account's prepaid balance. Null when unknown or when the account has none.
     */
    prepaid: Prepaid | null;
    /**
     * The prepared images and snapshots, counted together, that the account holds and may hold. Optional: absent or null when the provider does not report it.
     */
    stored_artifacts?: StoredArtifacts | null;
};

export type StoredArtifacts = {
    /**
     * Prepared images and snapshots, counted together, that the account holds. Null when not reported.
     */
    used: number | null;
    /**
     * The most that the account may hold at once. Null when not reported.
     */
    limit: number | null;
};

export type StartWindow = {
    /**
     * The length of the window
     */
    window_seconds: number;
    /**
     * Starts counted in the window so far.
     */
    used: number;
    /**
     * Starts that the window allows.
     */
    limit: number;
    /**
     * Starts left in the window.
     */
    remaining: number;
};

export type Concurrency = {
    /**
     * Sandboxes that count against the cap now.
     */
    active: number;
    /**
     * The most sandboxes that may count at once.
     */
    limit: number;
};

export type Prepaid = {
    /**
     * The prepaid balance, in US dollars.
     */
    balance_usd: Decimal;
    /**
     * Whether the account owes a payment that the provider has not received.
     */
    past_due: boolean;
};

export type CostLine = {
    item: PriceItem;
    /**
     * The quantity that the amount was priced from, or that the line reports, in `unit`. Required when the cost's `source` is `calculated` or `usage`.
     */
    quantity?: Decimal;
    /**
     * The unit of `quantity`. Required when the cost's `source` is `calculated` or `usage`.
     */
    unit?: PriceUnit;
    /**
     * The amount in US dollars. Null exactly when the cost's `source` is `usage`.
     */
    amount_usd: Decimal | null;
    /**
     * The start of the period that the line covers. It may be a billing period (such as an hour) that contains the usage. With `end` null it is an open period, which runs up to `as_of`.
     */
    start?: Timestamp | null;
    /**
     * The end of the period. Both `start` and `end` null: the line covers no period, as a fee does. `start` set and `end` null: an open period, allowed only while the status is `accruing`.
     */
    end?: Timestamp | null;
};

/**
 * What the account was charged between `start` and `end`. Each line has an `item` and an `amount_usd`, and a `quantity` and `unit` when the `source` is `calculated` or `usage`. A `usage` account cost states quantities from the provider's own records and no amounts, as a `usage` sandbox `Cost` does.
 */
export type AccountCost = {
    start: Timestamp;
    end: Timestamp;
    /**
     * `final` means that the figures will not change. A window that reaches into the provider's open billing period is `accruing`.
     */
    status: 'accruing' | 'final' | (string & {});
    /**
     * The sum of the line amounts, in US dollars at the provider's published list price, before any plan, free tier, trial, credit or discount. Null while the status is `accruing` and nothing is metered yet, and always null when the `source` is `usage`.
     */
    total_usd: Decimal | null;
    /**
     * As for `Cost`.
     */
    source: 'reported' | 'calculated' | 'usage' | (string & {});
    lines: Array<CostLine>;
    /**
     * The time up to which these figures count usage. It may be earlier than the time of the read.
     */
    as_of: Timestamp;
};

/**
 * The costs of several sandboxes read in one call (`cost.batch`).
 */
export type CostBatch = {
    /**
     * One `Cost` for each sandbox the provider found, in any order, each with its `sandbox_id`. A sandbox that was asked for and is not here was not found by this read.
     */
    costs: Array<Cost>;
};

export type DestroyResult = {
    sandbox_id: string;
    state: 'destroying' | 'destroyed' | (string & {});
};

export type SnapshotRequest = {
    /**
     * What to capture. Null means the `keeps` of the variant the sandbox was created with; a value that no claimed variant offers is `unsupported`.
     */
    keeps?: 'files_only' | 'files_and_memory' | (string & {});
    /**
     * The snapshot's labels.
     */
    labels?: Labels;
};

/**
 * Returned by `snapshot_create`, `snapshot_get` and `snapshot_list`.
 */
export type Snapshot = {
    /**
     * The snapshot id, chosen by the provider and never reused.
     */
    id: string;
    /**
     * The sandbox it was taken from.
     */
    sandbox_id: string;
    /**
     * That sandbox's class; a restore creates a sandbox of this class.
     */
    sandbox_class: string;
    /**
     * `ready`: restorable. `saving`: not yet. `failed`: never will be.
     */
    state: 'saving' | 'ready' | 'failed' | (string & {});
    /**
     * What it captured.
     */
    keeps: 'files_only' | 'files_and_memory' | (string & {});
    size: SandboxSize;
    /**
     * The bytes the provider stores for it, when the provider knows.
     */
    stored_bytes: number | null;
    labels: Labels;
    /**
     * The capture moment.
     */
    created_at: Timestamp;
    /**
     * When it stops being restorable; null means until it is deleted.
     */
    expires_at: Timestamp | null;
};

export type SnapshotPage = {
    snapshots: Array<Snapshot>;
    /**
     * Opaque. Null means that this page is the last one.
     */
    next_cursor: string | null;
};

export type SnapshotDeleteResult = {
    snapshot_id: string;
    state: 'deleting' | 'deleted' | (string & {});
};

/**
 * The image's own settings, resolved by the caller from the registry. The provider applies them as the defaults of a sandbox made from the image, and reaches no registry.
 */
export type ImageConfig = {
    env?: Env;
    workdir?: FilePath | null;
    /**
     * A user name or numeric id.
     */
    user?: string | null;
    entrypoint?: Array<string> | null;
    cmd?: Array<string> | null;
    /**
     * True when the image's CMD starts a machine init (systemd or similar) as process 1. The caller resolves it from the image; the provider never reads the image to find out. Absent or null: not known.
     */
    init?: boolean | null;
    /**
     * The name of the numeric `user`, resolved by the caller from the image's `/etc/passwd`. Absent or null: `user` is a name already, or the caller could not resolve it.
     */
    user_name?: string | null;
    /**
     * The home directory of `user`, resolved by the caller from the image. Absent or null means that it is not known.
     */
    home?: FilePath | null;
};

/**
 * The part `request` of `image_prepare`.
 */
export type ImageRequest = {
    /**
     * Exactly one of: a public OCI image, a private OCI image (the credentials are write-only: never returned, never logged), a Dockerfile (its text; the build context is the part `context`), or an OCI `reference` that a routed class's router resolves (routed classes only, `provider-api.md` section 27).
     */
    source: {
        /**
         * The image reference.
         */
        oci: string;
        digest: ImageDigest;
        config: ImageConfig;
    } | {
        /**
         * The image reference.
         */
        private_oci: string;
        digest: ImageDigest;
        config: ImageConfig;
        credentials: RegistryCredentials;
    } | {
        /**
         * The Dockerfile text.
         */
        dockerfile: string;
        /**
         * The caller's resolution of the Dockerfile's single `FROM` image, so that the provider reaches no registry to read it. Absent when the caller did not resolve it.
         */
        base?: {
            /**
             * The FROM image reference.
             */
            oci: string;
            digest: ImageDigest;
            config: ImageConfig;
        };
    } | {
        /**
         * An OCI image reference by tag or digest, which the router resolves (routed classes only). A class that is not routed refuses this form with `unsupported`.
         */
        reference: string;
        /**
         * The private-registry credential, as for `private_oci` (write-only).
         */
        credentials?: RegistryCredentials;
    };
    /**
     * The size that a sandbox made from the image must start with; null means any size.
     */
    resources?: ImageResources | null;
    /**
     * The image's labels.
     */
    labels?: Labels;
    /**
     * The routes a router prepares the image on (routed classes only, `provider-api.md` section 27); absent: every route of the class that can prepare the source. A class that is not routed refuses it with `unsupported` and prepares nothing.
     */
    preferences?: Preferences;
};

/**
 * The image's content digest, resolved by the caller.
 */
export type ImageDigest = string;

/**
 * What a prepared image is tied to. A field that is absent is not bound. In a class's `image_binds`, `cpu_min` names `cpu`, `memory_min_mib` names `memory_mib` and `disk_min_mib` names `disk_mib`; `region` and `kernel` name themselves.
 */
export type ImageResources = {
    cpu?: number;
    memory_mib?: number;
    disk_mib?: number;
    region?: string;
    kernel?: string;
};

/**
 * Returned by `image_prepare`, `image_get` and `image_list`.
 */
export type PreparedImage = {
    /**
     * The image id, chosen by the provider and never reused. `create` takes it as `image: {provider_artifact: <id>}`.
     */
    id: string;
    /**
     * `ready`: a sandbox can start from it. `preparing`: not yet. `failed`: never will be.
     */
    state: 'preparing' | 'ready' | 'failed' | (string & {});
    /**
     * Why it failed, when the state is `failed`; null otherwise.
     */
    error: Error | null;
    /**
     * The size that the image is bound to, or null when a sandbox of any size can start from it.
     */
    resources: ImageResources | null;
    /**
     * The bytes the provider stores for it, when the provider knows.
     */
    stored_bytes: number | null;
    labels: Labels;
    created_at: Timestamp;
    /**
     * When a sandbox last started from the image, when the provider reports it; absent or null otherwise. A caller that retires images nobody uses reads it, and never reads a missing value as unused.
     */
    last_used_at?: Timestamp | null;
    /**
     * One entry per route a routed class prepares the image on (routed classes only; the image's own `state` follows `provider-api.md` section 27). Absent or null on a class that is not routed.
     */
    routes?: Array<{
        /**
         * The route's provider id.
         */
        provider: string;
        /**
         * The class the route serves, or null.
         */
        class: string | null;
        /**
         * The route's region, or null.
         */
        region: string | null;
        /**
         * Whether the image can start a sandbox on this route.
         */
        state: 'preparing' | 'ready' | 'failed' | (string & {});
        /**
         * Why the prepare on this route failed, when `state` is `failed`.
         */
        error: Error | null;
    }> | null;
};

export type ImagePage = {
    images: Array<PreparedImage>;
    /**
     * Opaque. Null means that this page is the last one.
     */
    next_cursor: string | null;
};

export type ImageDeleteResult = {
    id: string;
    state: 'deleting' | 'deleted' | (string & {});
};

export type RunRequest = {
    /**
     * The program and its arguments, run directly without a shell. An element whose POSIX shell quoting (`shlex.quote` in Python) is at most 32768 bytes reaches the program unchanged; a caller sends larger input as a file.
     */
    argv: Array<string>;
    /**
     * Working directory. Null means the class's default (`default_cwd`). A missing directory is `not_found`.
     */
    cwd?: FilePath | null;
    /**
     * Variables added to the sandbox's environment for this command only.
     */
    env?: Env;
    /**
     * How long the command may run, at most `limits.run_timeout_ms`.
     */
    timeout_ms?: number;
    /**
     * Bytes kept per stream, at most `limits.output_bytes`.
     */
    output_limit_bytes?: number;
    /**
     * The named user who runs the command. Null means the class's default user. A user the sandbox does not have is `not_found`, and the command does not run. A class that does not claim `user_selection` with `commands: true` answers `unsupported`.
     */
    user?: UserName | null;
    /**
     * `text` returns `stdout` and `stderr` as UTF-8 text. `base64` returns the exact bytes of each stream as `stdout_base64` and `stderr_base64`, and leaves `stdout` and `stderr` empty. A class that does not list `run.base64` in `operations` answers `unsupported` to `base64`.
     */
    output?: 'text' | 'base64' | (string & {});
};

export type RunResult = {
    /**
     * The exit status; 128 + N when signal N ended it; null only when `timed_out`.
     */
    exit_code: number | null;
    /**
     * The first `output_limit_bytes` bytes of stdout, decoded as UTF-8 with invalid bytes replaced by U+FFFD.
     */
    stdout: string;
    /**
     * The first `output_limit_bytes` bytes of stderr, decoded as UTF-8 with invalid bytes replaced by U+FFFD.
     */
    stderr: string;
    /**
     * Present only when the request asked for `output: base64`: the first `output_limit_bytes` bytes of stdout, exactly. `stdout` is then empty.
     */
    stdout_base64?: string;
    /**
     * Present only when the request asked for `output: base64`: the first `output_limit_bytes` bytes of stderr, exactly. `stderr` is then empty.
     */
    stderr_base64?: string;
    /**
     * True when stdout was longer than the limit.
     */
    stdout_truncated: boolean;
    /**
     * True when stderr was longer than the limit.
     */
    stderr_truncated: boolean;
    /**
     * True when `timeout_ms` passed before the command exited. The provider ended the command and every process that it started.
     */
    timed_out: boolean;
};

/**
 * What an entry is: a regular file, a directory, a symbolic link (never followed), or `other` (a FIFO, a socket or a device).
 */
export type EntryType = 'file' | 'directory' | 'symlink' | 'other' | (string & {});

export type DirectoryEntry = {
    /**
     * The entry's name, UTF-8 with invalid bytes replaced by U+FFFD.
     */
    name: string;
    type: EntryType;
    /**
     * The entry's own size in bytes, as `lstat` reports it.
     */
    size: number;
};

export type DirectoryPage = {
    /**
     * Entries in the byte order of their names.
     */
    entries: Array<DirectoryEntry>;
    /**
     * Opaque. Null means that this page is the last one.
     */
    next_cursor: string | null;
};

export type PathInfo = unknown & {
    exists: boolean;
    /**
     * The type of the entry, null when none exists.
     */
    type: EntryType | null;
};

export type MkdirRequest = {
    path: FilePath;
    /**
     * True also creates every missing ancestor.
     */
    parents?: boolean;
};

export type FileInfo = {
    path: FilePath;
    /**
     * The bytes written.
     */
    size: number;
};

export type ProcessStartRequest = {
    /**
     * As for `run`.
     */
    argv: Array<string>;
    /**
     * As for `run`.
     */
    cwd?: FilePath | null;
    /**
     * As for `run`.
     */
    env?: Env;
    /**
     * Keep stdin open for `process.write_stdin` (needs the `processes` section with `input`).
     */
    stdin?: boolean;
    /**
     * As for `run`, with the `process_start` knob of `user_selection` in place of `commands`.
     */
    user?: UserName | null;
};

export type Process = {
    /**
     * The process id. It names one process in the sandbox for as long as the provider keeps any record of it.
     */
    id: string;
    sandbox_id: string;
    started_at: Timestamp;
};

export type OutputChunk = {
    stream: 'stdout' | 'stderr' | (string & {});
    data: string;
};

export type OutputPage = unknown & {
    /**
     * New output in the order that each stream wrote it; the order between the two streams is unspecified.
     */
    chunks: Array<OutputChunk>;
    /**
     * Pass it to the next call to continue.
     */
    next_cursor: string;
    /**
     * True when output between `cursor` and the first chunk was discarded.
     */
    gap: boolean;
    /**
     * Stdout reached end of file.
     */
    stdout_closed: boolean;
    /**
     * Stderr reached end of file.
     */
    stderr_closed: boolean;
    /**
     * Whether the process has exited.
     */
    state: 'running' | 'exited' | (string & {});
    /**
     * Set exactly when `state` is `exited`; 128 + N for signal N.
     */
    exit_code: number | null;
};

export type FileLinkRequest = {
    path: FilePath;
    operation: 'read' | 'write' | (string & {});
    /**
     * How long the link works.
     */
    lifetime_seconds: number;
    /**
     * The size of the file to write, when the operation is `write` and the provider needs it.
     */
    size?: number;
};

export type FileLink = {
    /**
     * The HTTP method to use on the URL.
     */
    method: string;
    /**
     * A provider-signed URL. It is sensitive: never log it.
     */
    url: string;
    /**
     * Headers to send with the request.
     */
    headers: {
        [key: string]: string;
    };
    /**
     * The multipart form field that carries the bytes, or null when the body is the raw bytes.
     */
    form_field?: string | null;
    expires_at: Timestamp;
    /**
     * True when the link may be used more than once.
     */
    reusable?: boolean;
};

export type ResumeRequest = {
    /**
     * The lifetime the sandbox has left: the timer ends it this many seconds after the resume. Only for a class that lists `resume.lifetime`; left out, the provider's timer does what it does without it.
     */
    lifetime_seconds?: number;
};

export type LifetimeExtendRequest = {
    /**
     * The sandbox may run at least this many seconds more from now.
     */
    seconds: number;
};

export type PreviewRequest = {
    port: Port;
    /**
     * `public`: anyone with the URL reaches the port. `private`: the request must carry the link's credential.
     */
    access?: 'public' | 'private' | (string & {});
    /**
     * The link stops working this many seconds after it is made. Null or absent: the provider's own lifetime.
     */
    lifetime_seconds?: number | null;
};

export type PreviewLink = {
    /**
     * An HTTPS URL that reaches the port. It is sensitive: never log it.
     */
    url: string;
    /**
     * Headers to send with each request.
     */
    headers: {
        [key: string]: string;
    };
    /**
     * When the link stops working; null when it does not expire.
     */
    expires_at: Timestamp | null;
    /**
     * Names the link for `preview_revoke`; null when the class cannot revoke a link.
     */
    id?: string | null;
    /**
     * What the link is. Absent means `public`.
     */
    access?: 'public' | 'private' | (string & {});
    /**
     * Where a private link's credential travels: `link` inside the URL, `header` in `headers`. Null for a public link and when absent.
     */
    credential?: 'link' | 'header' | (string & {});
};

export type LabelsUpdateRequest = {
    /**
     * Each key is set to its value; an empty string removes the key. At most 32 entries.
     */
    labels: {
        [key: string]: string;
    };
};

export type TcpLinkRequest = {
    port: Port;
};

export type TcpLink = {
    host: string;
    port: Port;
};

/**
 * A caller-chosen name for a terminal (8 to 63 characters of `a-z 0-9 -`, as for an idempotency key).
 */
export type TerminalId = string;

export type NetworkUpdateRequest = {
    policy: 'deny_all' | 'allowlist' | 'denylist' | 'open' | (string & {});
    /**
     * The entries of an `allowlist`: host names, IPv4 addresses and ranges (`vocabulary.md`, `network_lockdown`). Required and nonempty for an `allowlist`.
     */
    allow?: Array<string | {
        [key: string]: unknown;
    }>;
    /**
     * The entries of a `denylist`. Required and nonempty for a `denylist`.
     */
    deny?: Array<string | {
        [key: string]: unknown;
    }>;
};

export type TerminalRequest = {
    /**
     * Names the terminal so that `terminal_reattach` and `terminal_end` can reach it. Only a class that claims `terminal` with `reattach: true` accepts it (any other refuses it with `unsupported`). With an id, closing the connection detaches the terminal and its program keeps running (see `provider-api.md` section 16). Null: no reattach, and a closed connection ends the terminal.
     */
    id?: TerminalId | null;
    /**
     * The program to run on the terminal. Null means the default user's login shell (`bash -l` in a sandbox created without an image).
     */
    argv?: Array<string> | null;
    /**
     * As for `run`. A missing directory is `not_found`, reported when the link is connected.
     */
    cwd?: FilePath | null;
    /**
     * As for `run`.
     */
    env?: Env;
    /**
     * The terminal's width in characters.
     */
    columns?: number;
    /**
     * The terminal's height in lines.
     */
    rows?: number;
    /**
     * The `TERM` value that the program sees.
     */
    term?: string;
};

/**
 * The optional body of `terminal_reattach` (`provider-api.md` section 16).
 */
export type TerminalReattachRequest = {
    /**
     * The output bytes the caller has already received from the terminal. The connection carries output from that byte when the provider still holds it, and first sends a `gap` message then output from the oldest byte it holds otherwise. Only a class that claims `terminal` with `replay: true` accepts it; any other refuses it with `unsupported`.
     */
    output_offset?: number;
};

export type TerminalLink = {
    /**
     * A provider-signed, single-use `wss://` URL (`ws://` where plain HTTP is allowed). It is sensitive: never log it.
     */
    url: string;
    /**
     * Headers to send with the WebSocket handshake. They never include the consumer's credential.
     */
    headers: {
        [key: string]: string;
    };
    /**
     * 30 to 600 seconds after the call. A second connection, or one after this time, is refused with an HTTP status from 400 to 499 before the upgrade.
     */
    expires_at: Timestamp;
    /**
     * On a `replay` class's `terminal_reattach` link: the input bytes the terminal has accepted over its life, so a client settles input it sent before a disconnection and never sends it again. Absent on `terminal_open` and on classes without `replay`.
     */
    input_bytes?: number;
};

export type DeclarationResources = {
    kernel?: DeclarationKernel;
    kernel_features?: 'unknown' | Array<'fuse' | 'ebpf' | 'nested_cgroups' | 'netfilter' | (string & {})> | (string & {});
    outbound_traffic?: 'unknown' | Array<'http' | 'any_tcp' | 'udp' | (string & {})> | (string & {});
    outbound_ip_families?: 'unknown' | Array<'ipv4' | 'ipv6' | (string & {})> | (string & {});
    ipv4_destination_reach?: 'native' | 'nat64' | 'none' | 'unknown' | (string & {});
    guest_reserved_tcp_ports?: 'unknown' | Array<number> | (string & {});
    files_write_executable_effect?: 'preserved' | 'may_clear' | 'unverified' | (string & {});
    file_stream_max_bytes?: {
        read?: DeclarationBytesOrUnknown;
        write?: DeclarationBytesOrUnknown;
    };
    long_running?: DeclarationBooleanOrUnknown;
    size_is_ceiling?: DeclarationBooleanOrUnknown;
    burstable?: DeclarationBooleanOrUnknown;
    max_lifetime_seconds?: DeclarationPositiveNumber | DeclarationAtLeast | 'unlimited' | 'unknown' | (string & {});
    sizes?: 'unknown' | Array<DeclarationSize> | (string & {});
    default_size?: DeclarationDefaultSize;
    disk_mib?: DeclarationNumberOrUnknown;
    regions?: DeclarationStringListOrUnknown;
    default_region?: string;
    located_in?: DeclarationStringListOrUnknown;
    gpus?: DeclarationStringListOrUnknown;
    max_gpus?: DeclarationNumberOrUnknown;
    extendable_lifetime?: DeclarationBooleanOrUnknown;
    default_user?: string;
    default_cwd?: string;
    paused_retention_seconds?: DeclarationNumberOrUnknown;
    root?: 'unknown' | Array<'by_default' | 'sudo' | 'per_command' | (string & {})> | (string & {});
    arch?: 'unknown' | Array<'amd64' | 'arm64' | (string & {})> | (string & {});
    package_manager?: 'apt' | 'apk' | 'dnf' | 'pacman' | 'none' | 'unknown' | (string & {});
    libc?: 'glibc' | 'musl' | 'unknown' | (string & {});
    on_memory_exhausted?: 'process_killed' | 'sandbox_ended' | 'unknown' | (string & {});
    max_run_seconds?: DeclarationNumberOrUnknown;
    max_process_seconds?: DeclarationNumberOrUnknown;
    disk_in_memory?: DeclarationBooleanOrUnknown;
    egress_ips?: 'unknown' | Array<'published_ranges' | 'dedicated' | (string & {})> | (string & {});
    data_retention?: 'none' | 'safety' | 'retained' | 'unknown' | (string & {});
    inbound_from_sandboxes?: 'none' | 'same_account' | 'any_account' | 'unknown' | (string & {});
    compliance?: 'unknown' | Array<'soc2' | 'soc2_type2' | 'iso27001' | (string & {})> | (string & {});
    needs?: DeclarationNeeds;
    unmet_limits?: DeclarationUnmetLimits;
};

export type DeclarationKernel = 'shared' | 'filtered' | 'dedicated' | 'unknown' | (string & {});

export type DeclarationBytesOrUnknown = number | {
    at_least: number;
} | 'unknown' | (string & {});

export type DeclarationBooleanOrUnknown = boolean | 'unknown' | (string & {});

export type DeclarationPositiveNumber = number;

export type DeclarationAtLeast = {
    at_least: DeclarationPositiveNumber;
};

export type DeclarationSize = {
    cpu?: DeclarationSizeValue;
    memory_mib?: DeclarationSizeValue;
    disk_mib?: DeclarationSizeValue;
};

export type DeclarationSizeValue = DeclarationPositiveNumber | [
    DeclarationPositiveNumber,
    DeclarationPositiveNumber
];

export type DeclarationDefaultSize = 'unknown' | {
    cpu: DeclarationPositiveNumber;
    memory_mib: number;
    disk_mib?: number;
} | (string & {});

export type DeclarationNumberOrUnknown = DeclarationPositiveNumber | DeclarationAtLeast | 'unlimited' | 'unknown' | (string & {});

export type DeclarationStringListOrUnknown = 'unknown' | Array<string> | (string & {});

export type DeclarationNeeds = {
    [key: string]: Array<string>;
};

export type DeclarationUnmetLimits = {
    sizes?: {
        [key: string]: DeclarationSizeCeiling | 'unknown' | (string & {});
    };
    [key: string]: {
        [key: string]: number | 'unknown' | (string & {});
    } | {
        [key: string]: DeclarationSizeCeiling | 'unknown' | (string & {});
    } | undefined;
};

export type DeclarationSizeCeiling = {
    cpu: DeclarationPositiveNumber;
    memory_mib: number;
};

export type DeclarationLifetimeTimer = {
    enforced_by: 'provider' | 'router' | (string & {});
    counts_paused_time: DeclarationBooleanOrUnknown;
    at_end: 'paused' | 'stopped' | 'destroyed' | 'unknown' | Array<'paused' | 'stopped' | 'destroyed' | (string & {})> | (string & {});
    adjustable?: DeclarationBooleanOrUnknown;
    clearable?: DeclarationBooleanOrUnknown;
    step_seconds?: number | 'unknown' | (string & {});
    counts_from?: 'create' | 'ready' | 'unknown' | (string & {});
    min_seconds?: number | 'unknown' | (string & {});
    after_resume?: 'same' | 'pauses' | 'unknown' | (string & {});
};

export type DeclarationGates = {
    fuse_mount?: DeclarationGate;
    idle_shutdown?: DeclarationGate;
    pause_resume?: DeclarationGate;
    previews?: DeclarationGate;
    network_lockdown?: DeclarationGate;
    hidden_secrets?: DeclarationGate;
    snapshots?: DeclarationGate;
    volumes?: DeclarationGate;
    custom_images?: DeclarationGate;
    processes?: DeclarationGate;
    user_selection?: DeclarationGate;
    terminal?: DeclarationGate;
    docker?: DeclarationGate;
    tcp_ports?: DeclarationGate;
    desktop?: DeclarationGate;
    file_links?: DeclarationGate;
};

export type DeclarationGate = 'unsupported' | Array<DeclarationVariant> | (string & {});

export type DeclarationVariant = unknown & {
    on_idle?: DeclarationKnobValue;
    keeps?: DeclarationKnobValue;
    custom_idle_time?: DeclarationBooleanOrUnknown;
    auto_wake?: DeclarationBooleanOrUnknown;
    access?: DeclarationKnobValue;
    credential?: DeclarationKnobValue;
    revocable?: DeclarationBooleanOrUnknown;
    link_lifetime_seconds?: DeclarationNumberOrUnknown;
    websocket?: DeclarationBooleanOrUnknown;
    loopback?: DeclarationBooleanOrUnknown;
    any_port?: DeclarationBooleanOrUnknown;
    survives_pause?: DeclarationBooleanOrUnknown;
    reserved_ports?: Array<number>;
    policy?: DeclarationPolicyValue;
    changeable?: DeclarationBooleanOrUnknown;
    switchable?: DeclarationBooleanOrUnknown;
    rotates?: DeclarationBooleanOrUnknown;
    scrubs_responses?: DeclarationBooleanOrUnknown;
    header_templates?: DeclarationBooleanOrUnknown;
    transparent?: DeclarationBooleanOrUnknown;
    injection?: DeclarationKnobValue;
    intercepts?: DeclarationKnobValue;
    original_after?: DeclarationKnobValue;
    deletable?: DeclarationBooleanOrUnknown;
    retention_seconds?: DeclarationNumberOrUnknown;
    sharing?: DeclarationKnobValue;
    read_only_mounts?: DeclarationBooleanOrUnknown;
    kind?: DeclarationKnobValue;
    source?: DeclarationKnobValue;
    prepared?: DeclarationBooleanOrUnknown;
    runs_entrypoint?: DeclarationBooleanOrUnknown;
    build_context?: DeclarationBooleanOrUnknown;
    image_config?: DeclarationKnobValue;
    image_defaults?: DeclarationBooleanOrUnknown;
    networking?: DeclarationKnobValue;
    tls?: DeclarationKnobValue;
    live_view?: DeclarationBooleanOrUnknown;
    operations?: DeclarationKnobValue;
    user_selection?: DeclarationBooleanOrUnknown;
    max_ports?: DeclarationNumberOrUnknown;
    max_allow?: DeclarationNumberOrUnknown;
    max_deny?: DeclarationNumberOrUnknown;
    allow_wildcards?: DeclarationBooleanOrUnknown;
    inject_wildcards?: DeclarationBooleanOrUnknown;
    entry_kinds?: 'unknown' | Array<'names' | 'addresses' | (string & {})> | (string & {});
    max_mounts?: DeclarationNumberOrUnknown;
    max_tcp_ports?: DeclarationNumberOrUnknown;
    max_inject_into?: DeclarationNumberOrUnknown;
    idle_seconds?: DeclarationPositiveNumber;
    ports?: Array<number>;
    allow?: Array<string>;
    deny?: Array<string>;
    inject_into?: Array<string>;
    mounts?: Array<{
        [key: string]: unknown;
    }>;
    image?: string | {
        [key: string]: unknown;
    };
    resizes_on_restore?: DeclarationBooleanOrUnknown;
    input?: DeclarationBooleanOrUnknown;
    cancel?: DeclarationBooleanOrUnknown;
    reattach?: DeclarationBooleanOrUnknown;
    commands?: DeclarationBooleanOrUnknown;
    files_write?: DeclarationBooleanOrUnknown;
    process_start?: DeclarationBooleanOrUnknown;
    needs?: DeclarationNeeds;
    conflicts?: Array<string>;
};

export type DeclarationKnobValue = string | boolean | number | Array<string | boolean | number> | DeclarationAtLeast;

export type DeclarationPolicyValue = 'deny_all' | 'allowlist' | 'denylist' | 'open' | 'unknown' | Array<'deny_all' | 'allowlist' | 'denylist' | 'open' | (string & {})> | (string & {});

export type DeclarationLimit = DeclarationNumberOrUnknown;

export type RequestResources = {
    cpu_min?: number;
    memory_min_mib?: number;
    disk_min_mib?: number;
    extendable_lifetime?: boolean;
    region?: string;
    gpu_count?: number;
    gpu_model?: string | Array<string>;
    kernel?: 'shared' | 'filtered' | 'dedicated' | Array<'shared' | 'filtered' | 'dedicated' | (string & {})> | (string & {});
    kernel_features?: Array<'fuse' | 'ebpf' | 'nested_cgroups' | 'netfilter' | (string & {})>;
    outbound_traffic?: Array<'http' | 'any_tcp' | 'udp' | (string & {})>;
    outbound_ip_families?: Array<'ipv4' | 'ipv6' | (string & {})>;
    long_running?: boolean;
    size_is_ceiling?: boolean;
    burstable?: boolean;
    paused_retention_seconds?: number;
    root?: 'by_default' | 'sudo' | 'per_command' | Array<'by_default' | 'sudo' | 'per_command' | (string & {})> | (string & {});
    arch?: 'amd64' | 'arm64' | Array<'amd64' | 'arm64' | (string & {})> | (string & {});
    package_manager?: 'apt' | 'apk' | 'dnf' | 'pacman' | 'none' | Array<'apt' | 'apk' | 'dnf' | 'pacman' | 'none' | (string & {})> | (string & {});
    libc?: 'glibc' | 'musl' | Array<'glibc' | 'musl' | (string & {})> | (string & {});
    on_memory_exhausted?: 'process_killed' | 'sandbox_ended' | Array<'process_killed' | 'sandbox_ended' | (string & {})> | (string & {});
    run_seconds?: number;
    process_seconds?: number;
    egress_ips?: 'published_ranges' | 'dedicated' | Array<'published_ranges' | 'dedicated' | (string & {})> | (string & {});
    inbound_from_sandboxes?: 'none' | 'same_account' | 'any_account' | Array<'none' | 'same_account' | 'any_account' | (string & {})> | (string & {});
    data_retention?: 'none' | 'safety' | 'retained' | Array<'none' | 'safety' | 'retained' | (string & {})> | (string & {});
    compliance?: Array<'soc2' | 'soc2_type2' | 'iso27001' | (string & {})>;
    file_stream_bytes?: {
        read?: number;
        write?: number;
    };
};

export type RequestRequirements = {
    fuse_mount?: {
        [key: string]: never;
    };
    idle_shutdown?: unknown & {
        on_idle?: 'paused' | 'stopped' | 'destroyed' | Array<'paused' | 'stopped' | 'destroyed' | (string & {})> | (string & {});
        custom_idle_time?: boolean;
        auto_wake?: boolean;
        idle_seconds?: number;
    };
    pause_resume?: {
        keeps?: 'files_only' | 'files_and_memory' | Array<'files_only' | 'files_and_memory' | (string & {})> | (string & {});
    };
    previews?: {
        access: 'any' | 'public' | 'private' | Array<'public' | 'private' | (string & {})> | (string & {});
        credential?: 'link' | 'header' | Array<'link' | 'header' | (string & {})> | (string & {});
        revocable?: boolean;
        link_lifetime_seconds?: number;
        websocket?: boolean;
        loopback?: boolean;
        any_port?: boolean;
        survives_pause?: boolean;
        ports: Array<number>;
    };
    network_lockdown?: unknown & {
        policy: 'deny_all' | 'allowlist' | 'denylist' | 'open' | (string & {});
        changeable?: boolean;
        switchable?: boolean;
        switches_to?: Array<'deny_all' | 'allowlist' | 'denylist' | 'open' | (string & {})>;
        allow?: Array<string>;
        deny?: Array<string>;
    };
    hidden_secrets?: {
        rotates?: boolean;
        scrubs_responses?: boolean;
        transparent?: boolean;
        injection?: 'sets_header' | Array<'sets_header'> | (string & {});
        intercepts?: 'injected_hosts' | 'all_https' | Array<'injected_hosts' | 'all_https' | (string & {})> | (string & {});
        header_templates?: boolean;
        headers?: Array<{
            name: string;
            prefix?: string;
            suffix?: string;
        }>;
        inject_into: Array<RequestHostname>;
    };
    snapshots?: {
        keeps?: 'files_only' | 'files_and_memory' | Array<'files_only' | 'files_and_memory' | (string & {})> | (string & {});
        original_after: 'any' | 'continues' | 'briefly_paused' | 'terminated' | Array<'continues' | 'briefly_paused' | 'terminated' | (string & {})> | (string & {});
        deletable?: boolean;
        retention_seconds?: number;
    };
    volumes?: {
        sharing?: 'one_sandbox' | 'many_writers' | Array<'one_sandbox' | 'many_writers' | (string & {})> | (string & {});
        read_only_mounts?: boolean;
        kind: 'any' | 'filesystem' | 'object_store' | Array<'filesystem' | 'object_store' | (string & {})> | (string & {});
        mounts: Array<{
            provider: RequestProviderName;
            volume: string;
            path: string;
            read_only?: boolean;
        }>;
    };
    custom_images?: {
        prepared?: boolean;
        runs_entrypoint?: boolean;
        image_defaults?: boolean;
        image_config?: Array<'env' | 'workdir' | 'user' | (string & {})>;
        build_context?: boolean;
    };
    user_selection?: {
        commands?: boolean;
        files_write?: boolean;
        process_start?: boolean;
    };
    processes?: {
        input?: boolean;
        cancel?: boolean;
        reattach?: boolean;
    };
    terminal?: {
        reattach?: boolean;
    };
    docker?: {
        networking?: 'host' | Array<'host'> | (string & {});
    };
    tcp_ports?: {
        tls: 'any' | 'none' | Array<'none'> | (string & {});
        ports: Array<number>;
    };
    desktop?: {
        live_view?: boolean;
    };
    file_links?: {
        operations?: Array<'read' | 'write' | (string & {})>;
        user_selection?: boolean;
        link_lifetime_seconds?: number;
        revocable?: boolean;
    };
    [key: string]: {
        [key: string]: unknown;
    } | {
        [key: string]: never;
    } | (unknown & {
        on_idle?: 'paused' | 'stopped' | 'destroyed' | Array<'paused' | 'stopped' | 'destroyed' | (string & {})> | (string & {});
        custom_idle_time?: boolean;
        auto_wake?: boolean;
        idle_seconds?: number;
    }) | {
        keeps?: 'files_only' | 'files_and_memory' | Array<'files_only' | 'files_and_memory' | (string & {})> | (string & {});
    } | {
        access: 'any' | 'public' | 'private' | Array<'public' | 'private' | (string & {})> | (string & {});
        credential?: 'link' | 'header' | Array<'link' | 'header' | (string & {})> | (string & {});
        revocable?: boolean;
        link_lifetime_seconds?: number;
        websocket?: boolean;
        loopback?: boolean;
        any_port?: boolean;
        survives_pause?: boolean;
        ports: Array<number>;
    } | (unknown & {
        policy: 'deny_all' | 'allowlist' | 'denylist' | 'open' | (string & {});
        changeable?: boolean;
        switchable?: boolean;
        switches_to?: Array<'deny_all' | 'allowlist' | 'denylist' | 'open' | (string & {})>;
        allow?: Array<string>;
        deny?: Array<string>;
    }) | {
        rotates?: boolean;
        scrubs_responses?: boolean;
        transparent?: boolean;
        injection?: 'sets_header' | Array<'sets_header'> | (string & {});
        intercepts?: 'injected_hosts' | 'all_https' | Array<'injected_hosts' | 'all_https' | (string & {})> | (string & {});
        header_templates?: boolean;
        headers?: Array<{
            name: string;
            prefix?: string;
            suffix?: string;
        }>;
        inject_into: Array<RequestHostname>;
    } | {
        keeps?: 'files_only' | 'files_and_memory' | Array<'files_only' | 'files_and_memory' | (string & {})> | (string & {});
        original_after: 'any' | 'continues' | 'briefly_paused' | 'terminated' | Array<'continues' | 'briefly_paused' | 'terminated' | (string & {})> | (string & {});
        deletable?: boolean;
        retention_seconds?: number;
    } | {
        sharing?: 'one_sandbox' | 'many_writers' | Array<'one_sandbox' | 'many_writers' | (string & {})> | (string & {});
        read_only_mounts?: boolean;
        kind: 'any' | 'filesystem' | 'object_store' | Array<'filesystem' | 'object_store' | (string & {})> | (string & {});
        mounts: Array<{
            provider: RequestProviderName;
            volume: string;
            path: string;
            read_only?: boolean;
        }>;
    } | {
        prepared?: boolean;
        runs_entrypoint?: boolean;
        image_defaults?: boolean;
        image_config?: Array<'env' | 'workdir' | 'user' | (string & {})>;
        build_context?: boolean;
    } | {
        commands?: boolean;
        files_write?: boolean;
        process_start?: boolean;
    } | {
        input?: boolean;
        cancel?: boolean;
        reattach?: boolean;
    } | {
        reattach?: boolean;
    } | {
        networking?: 'host' | Array<'host'> | (string & {});
    } | {
        tls: 'any' | 'none' | Array<'none'> | (string & {});
        ports: Array<number>;
    } | {
        live_view?: boolean;
    } | {
        operations?: Array<'read' | 'write' | (string & {})>;
        user_selection?: boolean;
        link_lifetime_seconds?: number;
        revocable?: boolean;
    } | undefined;
};

export type RequestHostname = unknown | unknown;

export type RequestProviderName = string;

export type RequestImage = string | {
    dockerfile: string;
} | {
    private_oci: string;
} | {
    provider_artifact: string;
    provider: RequestProviderName;
};

/**
 * The sandbox id that the provider chose.
 */
export type SandboxId = string;

/**
 * The preview id that `preview_link` returned.
 */
export type PreviewId = string;

/**
 * The `id` that `terminal_open` was given.
 */
export type TerminalId2 = TerminalId;

/**
 * The snapshot id that the provider chose.
 */
export type SnapshotId = string;

/**
 * The prepared image id that the provider chose.
 */
export type ImageId = string;

/**
 * The process id that the provider chose.
 */
export type ProcessId = string;

/**
 * An absolute path in the filesystem that commands see.
 */
export type FilePathQuery = FilePath;

/**
 * 8 to 63 characters from `a-z 0-9 -`, starting with a letter or a digit (a UUID fits). Within 24 hours a repeated create with the same key never makes a second sandbox.
 */
export type IdempotencyKey = string;

/**
 * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
 */
export type IdempotencyKeyOptional = string;

/**
 * Only for a router (section 27): destroy without first saving the sandbox's `write` router volume, which loses what was written since its last save. Default false. A provider with no routed class refuses it.
 */
export type DiscardUnsaved = boolean;

export type DiscoveryData = {
    body?: never;
    path?: never;
    query?: never;
    url: '/v1/discovery';
};

export type DiscoveryErrors = {
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type DiscoveryError = DiscoveryErrors[keyof DiscoveryErrors];

export type DiscoveryResponses = {
    /**
     * The discovery document.
     */
    200: Discovery;
};

export type DiscoveryResponse = DiscoveryResponses[keyof DiscoveryResponses];

export type MatchData = {
    body: CreateRequest;
    path?: never;
    query?: never;
    url: '/v1/match';
};

export type MatchErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The account reached its plan, spending or concurrency limit.
     */
    402: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type MatchError = MatchErrors[keyof MatchErrors];

export type MatchResponses = {
    /**
     * The routes `create` would try, then the routes it ruled out.
     */
    200: MatchResult;
};

export type MatchResponse = MatchResponses[keyof MatchResponses];

export type ListData = {
    body?: never;
    path?: never;
    query?: {
        /**
         * `<key>=<value>`; may repeat. A sandbox matches when it has every given label with exactly that value. The first `=` separates the key from the value.
         */
        label?: Array<string>;
        /**
         * The `next_cursor` of the previous page.
         */
        cursor?: string;
        /**
         * Page size, 1 to `limits.list_limit` of discovery.
         */
        limit?: number;
    };
    url: '/v1/sandboxes';
};

export type ListErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type ListError = ListErrors[keyof ListErrors];

export type ListResponses = {
    /**
     * One page of sandboxes.
     */
    200: SandboxPage;
};

export type ListResponse = ListResponses[keyof ListResponses];

export type CreateData = {
    body: CreateRequest;
    headers: {
        /**
         * 8 to 63 characters from `a-z 0-9 -`, starting with a letter or a digit (a UUID fits). Within 24 hours a repeated create with the same key never makes a second sandbox.
         */
        'Idempotency-Key': string;
    };
    path?: never;
    query?: never;
    url: '/v1/sandboxes';
};

export type CreateErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The account reached its plan, spending or concurrency limit.
     */
    402: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type CreateError = CreateErrors[keyof CreateErrors];

export type CreateResponses = {
    /**
     * The sandbox created by this call or found by its idempotency key.
     */
    201: Sandbox;
};

export type CreateResponse = CreateResponses[keyof CreateResponses];

export type DestroyData = {
    body?: never;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: {
        /**
         * Only for a router (section 27): destroy without first saving the sandbox's `write` router volume, which loses what was written since its last save. Default false. A provider with no routed class refuses it.
         */
        discard_unsaved?: boolean;
    };
    url: '/v1/sandboxes/{sandbox_id}';
};

export type DestroyErrors = {
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type DestroyError = DestroyErrors[keyof DestroyErrors];

export type DestroyResponses = {
    /**
     * The destroy was accepted.
     */
    200: DestroyResult;
};

export type DestroyResponse = DestroyResponses[keyof DestroyResponses];

export type GetData = {
    body?: never;
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}';
};

export type GetErrors = {
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type GetError = GetErrors[keyof GetErrors];

export type GetResponses = {
    /**
     * The sandbox.
     */
    200: Sandbox;
};

export type GetResponse = GetResponses[keyof GetResponses];

export type LabelsUpdateData = {
    body: LabelsUpdateRequest;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/labels';
};

export type LabelsUpdateErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type LabelsUpdateError = LabelsUpdateErrors[keyof LabelsUpdateErrors];

export type LabelsUpdateResponses = {
    /**
     * The sandbox with its new labels.
     */
    200: Sandbox;
};

export type LabelsUpdateResponse = LabelsUpdateResponses[keyof LabelsUpdateResponses];

export type NetworkUpdateData = {
    body: NetworkUpdateRequest;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/network';
};

export type NetworkUpdateErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type NetworkUpdateError = NetworkUpdateErrors[keyof NetworkUpdateErrors];

export type NetworkUpdateResponses = {
    /**
     * The new policy holds.
     */
    200: EmptyObject;
};

export type NetworkUpdateResponse = NetworkUpdateResponses[keyof NetworkUpdateResponses];

export type RunData = {
    body: RunRequest;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/run';
};

export type RunErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type RunError = RunErrors[keyof RunErrors];

export type RunResponses = {
    /**
     * The command ended, or timed out.
     */
    200: RunResult;
};

export type RunResponse = RunResponses[keyof RunResponses];

export type FilesRemoveData = {
    body?: never;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query: {
        /**
         * An absolute path in the filesystem that commands see.
         */
        path: FilePath;
        /**
         * True removes a non-empty directory with everything in it. Default false.
         */
        recursive?: boolean;
    };
    url: '/v1/sandboxes/{sandbox_id}/files';
};

export type FilesRemoveErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type FilesRemoveError = FilesRemoveErrors[keyof FilesRemoveErrors];

export type FilesRemoveResponses = {
    /**
     * The path is gone.
     */
    200: EmptyObject;
};

export type FilesRemoveResponse = FilesRemoveResponses[keyof FilesRemoveResponses];

export type FilesReadData = {
    body?: never;
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query: {
        /**
         * An absolute path in the filesystem that commands see.
         */
        path: FilePath;
    };
    url: '/v1/sandboxes/{sandbox_id}/files';
};

export type FilesReadErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * A file or body is over a declared limit.
     */
    413: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type FilesReadError = FilesReadErrors[keyof FilesReadErrors];

export type FilesReadResponses = {
    /**
     * The file's bytes.
     */
    200: Blob | File;
};

export type FilesReadResponse = FilesReadResponses[keyof FilesReadResponses];

export type FilesWriteData = {
    body: Blob | File;
    headers: {
        /**
         * The size of the body in bytes, at most `limits.file_bytes`.
         */
        'Content-Length': number;
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query: {
        /**
         * An absolute path in the filesystem that commands see.
         */
        path: FilePath;
        /**
         * The named user who creates the file, so that the file is owned by that user. Omitted means the class's default user. A user the sandbox does not have is `not_found`. A class that does not claim `user_selection` with `files_write: true` answers `unsupported`.
         */
        user?: UserName;
    };
    url: '/v1/sandboxes/{sandbox_id}/files';
};

export type FilesWriteErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * A file or body is over a declared limit.
     */
    413: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type FilesWriteError = FilesWriteErrors[keyof FilesWriteErrors];

export type FilesWriteResponses = {
    /**
     * Every byte is in the file.
     */
    200: FileInfo;
};

export type FilesWriteResponse = FilesWriteResponses[keyof FilesWriteResponses];

export type FilesExistsData = {
    body?: never;
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query: {
        /**
         * An absolute path in the filesystem that commands see.
         */
        path: FilePath;
    };
    url: '/v1/sandboxes/{sandbox_id}/files/exists';
};

export type FilesExistsErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type FilesExistsError = FilesExistsErrors[keyof FilesExistsErrors];

export type FilesExistsResponses = {
    /**
     * Whether the path exists.
     */
    200: PathInfo;
};

export type FilesExistsResponse = FilesExistsResponses[keyof FilesExistsResponses];

export type FilesListData = {
    body?: never;
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query: {
        /**
         * An absolute path in the filesystem that commands see.
         */
        path: FilePath;
        /**
         * The `next_cursor` of the page before. Opaque.
         */
        cursor?: string;
        /**
         * 1 to `limits.list_limit`; default 100.
         */
        limit?: number;
    };
    url: '/v1/sandboxes/{sandbox_id}/directories';
};

export type FilesListErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type FilesListError = FilesListErrors[keyof FilesListErrors];

export type FilesListResponses = {
    /**
     * One page of entries, in name order.
     */
    200: DirectoryPage;
};

export type FilesListResponse = FilesListResponses[keyof FilesListResponses];

export type FilesMkdirData = {
    body: MkdirRequest;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/directories';
};

export type FilesMkdirErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type FilesMkdirError = FilesMkdirErrors[keyof FilesMkdirErrors];

export type FilesMkdirResponses = {
    /**
     * The directory exists.
     */
    200: EmptyObject;
};

export type FilesMkdirResponse = FilesMkdirResponses[keyof FilesMkdirResponses];

export type ProcessStartData = {
    body: ProcessStartRequest;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/processes';
};

export type ProcessStartErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type ProcessStartError = ProcessStartErrors[keyof ProcessStartErrors];

export type ProcessStartResponses = {
    /**
     * The process started.
     */
    200: Process;
};

export type ProcessStartResponse = ProcessStartResponses[keyof ProcessStartResponses];

export type ProcessOutputData = {
    body?: never;
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
        /**
         * The process id that the provider chose.
         */
        process_id: string;
    };
    query?: {
        /**
         * The `next_cursor` of the previous call. Without it, reading starts at the oldest output still kept.
         */
        cursor?: string;
        /**
         * Holds the call until new output arrives, the process exits or the time passes, whichever is first. 0 to `limits.wait_ms`.
         */
        wait_ms?: number;
    };
    url: '/v1/sandboxes/{sandbox_id}/processes/{process_id}/output';
};

export type ProcessOutputErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type ProcessOutputError = ProcessOutputErrors[keyof ProcessOutputErrors];

export type ProcessOutputResponses = {
    /**
     * New output since the cursor.
     */
    200: OutputPage;
};

export type ProcessOutputResponse = ProcessOutputResponses[keyof ProcessOutputResponses];

export type CostData = {
    body?: never;
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: {
        /**
         * A lookup hint: when the caller knows the sandbox was created (the `created_at` that `create` or `get` returned). A provider whose usage records are kept by time may use it to bound where it looks for them, and **must not** report a cost from before it. A provider that knows the time itself ignores it. A provider that needs the time and gets none answers with its own error.
         */
        created_at?: Timestamp;
    };
    url: '/v1/sandboxes/{sandbox_id}/cost';
};

export type CostErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type CostError = CostErrors[keyof CostErrors];

export type CostResponses = {
    /**
     * The cost so far, or the final cost.
     */
    200: Cost;
};

export type CostResponse = CostResponses[keyof CostResponses];

export type CostCaptureData = {
    body?: never;
    headers: {
        /**
         * 8 to 63 characters from `a-z 0-9 -`, starting with a letter or a digit (a UUID fits). Within 24 hours a repeated create with the same key never makes a second sandbox.
         */
        'Idempotency-Key': string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/cost/capture';
};

export type CostCaptureErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type CostCaptureError = CostCaptureErrors[keyof CostCaptureErrors];

export type CostCaptureResponses = {
    /**
     * The captured cost.
     */
    200: Cost;
};

export type CostCaptureResponse = CostCaptureResponses[keyof CostCaptureResponses];

export type AccountCapacityData = {
    body?: never;
    path?: never;
    query?: never;
    url: '/v1/account/capacity';
};

export type AccountCapacityErrors = {
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type AccountCapacityError = AccountCapacityErrors[keyof AccountCapacityErrors];

export type AccountCapacityResponses = {
    /**
     * The account's capacity as of the time stated.
     */
    200: AccountCapacity;
};

export type AccountCapacityResponse = AccountCapacityResponses[keyof AccountCapacityResponses];

export type FilesLinkData = {
    body: FileLinkRequest;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/file-links';
};

export type FilesLinkErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type FilesLinkError = FilesLinkErrors[keyof FilesLinkErrors];

export type FilesLinkResponses = {
    /**
     * The link.
     */
    200: FileLink;
};

export type FilesLinkResponse = FilesLinkResponses[keyof FilesLinkResponses];

export type PauseData = {
    body: EmptyObject;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/pause';
};

export type PauseErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type PauseError = PauseErrors[keyof PauseErrors];

export type PauseResponses = {
    /**
     * The sandbox after the pause.
     */
    200: Sandbox;
};

export type PauseResponse = PauseResponses[keyof PauseResponses];

export type ResumeData = {
    body: ResumeRequest;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/resume';
};

export type ResumeErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type ResumeError = ResumeErrors[keyof ResumeErrors];

export type ResumeResponses = {
    /**
     * The sandbox after the resume.
     */
    200: Sandbox;
};

export type ResumeResponse = ResumeResponses[keyof ResumeResponses];

export type LifetimeExtendData = {
    body: LifetimeExtendRequest;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/lifetime';
};

export type LifetimeExtendErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type LifetimeExtendError = LifetimeExtendErrors[keyof LifetimeExtendErrors];

export type LifetimeExtendResponses = {
    /**
     * The sandbox with its new `ends_at`.
     */
    200: Sandbox;
};

export type LifetimeExtendResponse = LifetimeExtendResponses[keyof LifetimeExtendResponses];

export type ProcessCloseStdinData = {
    body?: never;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
        /**
         * The process id that the provider chose.
         */
        process_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/processes/{process_id}/stdin';
};

export type ProcessCloseStdinErrors = {
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type ProcessCloseStdinError = ProcessCloseStdinErrors[keyof ProcessCloseStdinErrors];

export type ProcessCloseStdinResponses = {
    /**
     * Stdin is closed.
     */
    200: EmptyObject;
};

export type ProcessCloseStdinResponse = ProcessCloseStdinResponses[keyof ProcessCloseStdinResponses];

export type ProcessWriteStdinData = {
    body: Blob | File;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
        /**
         * The process id that the provider chose.
         */
        process_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/processes/{process_id}/stdin';
};

export type ProcessWriteStdinErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * A file or body is over a declared limit.
     */
    413: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type ProcessWriteStdinError = ProcessWriteStdinErrors[keyof ProcessWriteStdinErrors];

export type ProcessWriteStdinResponses = {
    /**
     * The bytes were written.
     */
    200: EmptyObject;
};

export type ProcessWriteStdinResponse = ProcessWriteStdinResponses[keyof ProcessWriteStdinResponses];

export type ProcessCancelData = {
    body: EmptyObject;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
        /**
         * The process id that the provider chose.
         */
        process_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/processes/{process_id}/cancel';
};

export type ProcessCancelErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type ProcessCancelError = ProcessCancelErrors[keyof ProcessCancelErrors];

export type ProcessCancelResponses = {
    /**
     * The process was ended.
     */
    200: EmptyObject;
};

export type ProcessCancelResponse = ProcessCancelResponses[keyof ProcessCancelResponses];

export type PreviewLinkData = {
    body: PreviewRequest;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/previews';
};

export type PreviewLinkErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type PreviewLinkError = PreviewLinkErrors[keyof PreviewLinkErrors];

export type PreviewLinkResponses = {
    /**
     * The preview link.
     */
    200: PreviewLink;
};

export type PreviewLinkResponse = PreviewLinkResponses[keyof PreviewLinkResponses];

export type PreviewRevokeData = {
    body?: never;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
        /**
         * The preview id that `preview_link` returned.
         */
        preview_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/previews/{preview_id}';
};

export type PreviewRevokeErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type PreviewRevokeError = PreviewRevokeErrors[keyof PreviewRevokeErrors];

export type PreviewRevokeResponses = {
    /**
     * The revoke was accepted.
     */
    200: EmptyObject;
};

export type PreviewRevokeResponse = PreviewRevokeResponses[keyof PreviewRevokeResponses];

export type TcpLinkData = {
    body: TcpLinkRequest;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/tcp-links';
};

export type TcpLinkErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type TcpLinkError = TcpLinkErrors[keyof TcpLinkErrors];

export type TcpLinkResponses = {
    /**
     * The TCP link.
     */
    200: TcpLink;
};

export type TcpLinkResponse = TcpLinkResponses[keyof TcpLinkResponses];

export type SnapshotCreateData = {
    body: SnapshotRequest;
    headers: {
        /**
         * 8 to 63 characters from `a-z 0-9 -`, starting with a letter or a digit (a UUID fits). Within 24 hours a repeated create with the same key never makes a second sandbox.
         */
        'Idempotency-Key': string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/snapshots';
};

export type SnapshotCreateErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type SnapshotCreateError = SnapshotCreateErrors[keyof SnapshotCreateErrors];

export type SnapshotCreateResponses = {
    /**
     * The snapshot made by this call or found by its idempotency key.
     */
    201: Snapshot;
};

export type SnapshotCreateResponse = SnapshotCreateResponses[keyof SnapshotCreateResponses];

export type SnapshotListData = {
    body?: never;
    path?: never;
    query?: {
        /**
         * `<key>=<value>`; may repeat. A snapshot matches when it has every given label with exactly that value. The first `=` separates the key from the value.
         */
        label?: Array<string>;
        /**
         * Keep only the snapshots taken from this sandbox.
         */
        sandbox_id?: string;
        /**
         * The `next_cursor` of the previous page.
         */
        cursor?: string;
        /**
         * Page size, 1 to `limits.list_limit` of discovery.
         */
        limit?: number;
    };
    url: '/v1/snapshots';
};

export type SnapshotListErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type SnapshotListError = SnapshotListErrors[keyof SnapshotListErrors];

export type SnapshotListResponses = {
    /**
     * One page of snapshots.
     */
    200: SnapshotPage;
};

export type SnapshotListResponse = SnapshotListResponses[keyof SnapshotListResponses];

export type SnapshotDeleteData = {
    body?: never;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The snapshot id that the provider chose.
         */
        snapshot_id: string;
    };
    query?: never;
    url: '/v1/snapshots/{snapshot_id}';
};

export type SnapshotDeleteErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type SnapshotDeleteError = SnapshotDeleteErrors[keyof SnapshotDeleteErrors];

export type SnapshotDeleteResponses = {
    /**
     * The delete was accepted.
     */
    200: SnapshotDeleteResult;
};

export type SnapshotDeleteResponse = SnapshotDeleteResponses[keyof SnapshotDeleteResponses];

export type SnapshotGetData = {
    body?: never;
    path: {
        /**
         * The snapshot id that the provider chose.
         */
        snapshot_id: string;
    };
    query?: never;
    url: '/v1/snapshots/{snapshot_id}';
};

export type SnapshotGetErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type SnapshotGetError = SnapshotGetErrors[keyof SnapshotGetErrors];

export type SnapshotGetResponses = {
    /**
     * The snapshot.
     */
    200: Snapshot;
};

export type SnapshotGetResponse = SnapshotGetResponses[keyof SnapshotGetResponses];

export type SnapshotCostData = {
    body?: never;
    path: {
        /**
         * The snapshot id that the provider chose.
         */
        snapshot_id: string;
    };
    query?: never;
    url: '/v1/snapshots/{snapshot_id}/cost';
};

export type SnapshotCostErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type SnapshotCostError = SnapshotCostErrors[keyof SnapshotCostErrors];

export type SnapshotCostResponses = {
    /**
     * The cost so far, or the final cost.
     */
    200: Cost;
};

export type SnapshotCostResponse = SnapshotCostResponses[keyof SnapshotCostResponses];

export type ImageListData = {
    body?: never;
    path?: never;
    query?: {
        /**
         * `<key>=<value>`; may repeat. An image matches when it has every given label with exactly that value. The first `=` separates the key from the value.
         */
        label?: Array<string>;
        /**
         * The `next_cursor` of the previous page.
         */
        cursor?: string;
        /**
         * Page size, 1 to `limits.list_limit` of discovery.
         */
        limit?: number;
    };
    url: '/v1/images';
};

export type ImageListErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type ImageListError = ImageListErrors[keyof ImageListErrors];

export type ImageListResponses = {
    /**
     * One page of images.
     */
    200: ImagePage;
};

export type ImageListResponse = ImageListResponses[keyof ImageListResponses];

export type ImagePrepareData = {
    body: {
        request: ImageRequest;
        /**
         * A tar archive of the Dockerfile's build context, at most `limits.image_context_bytes`. The part may carry a `Content-Length` header; when it does, the provider receives it as `context_size`. It follows `request`.
         */
        context?: Blob | File;
    };
    headers: {
        /**
         * 8 to 63 characters from `a-z 0-9 -`, starting with a letter or a digit (a UUID fits). Within 24 hours a repeated create with the same key never makes a second sandbox.
         */
        'Idempotency-Key': string;
    };
    path?: never;
    query?: never;
    url: '/v1/images';
};

export type ImagePrepareErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The account reached its plan, spending or concurrency limit.
     */
    402: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * A file or body is over a declared limit.
     */
    413: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type ImagePrepareError = ImagePrepareErrors[keyof ImagePrepareErrors];

export type ImagePrepareResponses = {
    /**
     * The image started by this call or found by its idempotency key.
     */
    201: PreparedImage;
};

export type ImagePrepareResponse = ImagePrepareResponses[keyof ImagePrepareResponses];

export type ImageDeleteData = {
    body?: never;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The prepared image id that the provider chose.
         */
        image_id: string;
    };
    query?: never;
    url: '/v1/images/{image_id}';
};

export type ImageDeleteErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type ImageDeleteError = ImageDeleteErrors[keyof ImageDeleteErrors];

export type ImageDeleteResponses = {
    /**
     * The delete was accepted.
     */
    200: ImageDeleteResult;
};

export type ImageDeleteResponse = ImageDeleteResponses[keyof ImageDeleteResponses];

export type ImageGetData = {
    body?: never;
    path: {
        /**
         * The prepared image id that the provider chose.
         */
        image_id: string;
    };
    query?: never;
    url: '/v1/images/{image_id}';
};

export type ImageGetErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type ImageGetError = ImageGetErrors[keyof ImageGetErrors];

export type ImageGetResponses = {
    /**
     * The image.
     */
    200: PreparedImage;
};

export type ImageGetResponse = ImageGetResponses[keyof ImageGetResponses];

export type AccountCostData = {
    body?: never;
    path?: never;
    query: {
        /**
         * The start of the window, inclusive.
         */
        start: Timestamp;
        /**
         * The end of the window, exclusive. It is after `start`.
         */
        end: Timestamp;
    };
    url: '/v1/cost';
};

export type AccountCostErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
};

export type AccountCostError = AccountCostErrors[keyof AccountCostErrors];

export type AccountCostResponses = {
    /**
     * The account's cost for the window.
     */
    200: AccountCost;
};

export type AccountCostResponse = AccountCostResponses[keyof AccountCostResponses];

export type CostBatchData = {
    body?: never;
    path?: never;
    query: {
        /**
         * A sandbox to read, repeated once for each. At least one and at most `limits.cost_batch_max`, all different.
         */
        sandbox_id: Array<string>;
    };
    url: '/v1/costs';
};

export type CostBatchErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type CostBatchError = CostBatchErrors[keyof CostBatchErrors];

export type CostBatchResponses = {
    /**
     * The costs of the sandboxes the provider found.
     */
    200: CostBatch;
};

export type CostBatchResponse = CostBatchResponses[keyof CostBatchResponses];

export type ImageCostData = {
    body?: never;
    path: {
        /**
         * The prepared image id that the provider chose.
         */
        image_id: string;
    };
    query?: {
        /**
         * A lookup hint: the time the caller started the preparation. A provider whose usage records are kept by time may use it to bound where it looks, must not report a cost from before it, and ignores it when it knows the time itself.
         */
        created_at?: Timestamp;
    };
    url: '/v1/images/{image_id}/cost';
};

export type ImageCostErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type ImageCostError = ImageCostErrors[keyof ImageCostErrors];

export type ImageCostResponses = {
    /**
     * The cost so far, or the final cost.
     */
    200: Cost;
};

export type ImageCostResponse = ImageCostResponses[keyof ImageCostResponses];

export type TerminalOpenData = {
    body: TerminalRequest;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/terminals';
};

export type TerminalOpenErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type TerminalOpenError = TerminalOpenErrors[keyof TerminalOpenErrors];

export type TerminalOpenResponses = {
    /**
     * The terminal link.
     */
    200: TerminalLink;
};

export type TerminalOpenResponse = TerminalOpenResponses[keyof TerminalOpenResponses];

export type TerminalReattachData = {
    body?: TerminalReattachRequest;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
        /**
         * The `id` that `terminal_open` was given.
         */
        terminal_id: TerminalId;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/terminals/{terminal_id}/link';
};

export type TerminalReattachErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type TerminalReattachError = TerminalReattachErrors[keyof TerminalReattachErrors];

export type TerminalReattachResponses = {
    /**
     * The terminal link.
     */
    200: TerminalLink;
};

export type TerminalReattachResponse = TerminalReattachResponses[keyof TerminalReattachResponses];

export type TerminalEndData = {
    body?: never;
    headers?: {
        /**
         * Honoured on a class with `routed: true` (section 27); another provider may ignore it on this operation.
         */
        'Idempotency-Key'?: string;
    };
    path: {
        /**
         * The sandbox id that the provider chose.
         */
        sandbox_id: string;
        /**
         * The `id` that `terminal_open` was given.
         */
        terminal_id: TerminalId;
    };
    query?: never;
    url: '/v1/sandboxes/{sandbox_id}/terminals/{terminal_id}';
};

export type TerminalEndErrors = {
    /**
     * The request is malformed, has an unknown field, or has a value out of range.
     */
    400: ErrorResponse;
    /**
     * The token is missing, wrong or expired.
     */
    401: ErrorResponse;
    /**
     * The token is valid but may not do this.
     */
    403: ErrorResponse;
    /**
     * The sandbox, process, file or directory does not exist.
     */
    404: ErrorResponse;
    /**
     * The sandbox's state forbids the operation, or an `Idempotency-Key` was reused with a different body or while its create is in progress.
     */
    409: ErrorResponse;
    /**
     * The request names a class, region, size, image, section or value that this provider does not offer.
     */
    422: ErrorResponse;
    /**
     * The account sent too many requests.
     */
    429: ErrorResponse;
    /**
     * Any other failure on the provider's side.
     */
    500: ErrorResponse;
    /**
     * The provider cannot serve a valid request now: no capacity, or maintenance.
     */
    503: ErrorResponse;
    /**
     * The provider did not finish the operation in time.
     */
    504: ErrorResponse;
};

export type TerminalEndError = TerminalEndErrors[keyof TerminalEndErrors];

export type TerminalEndResponses = {
    /**
     * The terminal is ended.
     */
    200: EmptyObject;
};

export type TerminalEndResponse = TerminalEndResponses[keyof TerminalEndResponses];
