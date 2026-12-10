# -*- coding: utf-8 -*-
#
# Copyright (c) 2026 F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

"""Shared logic for the ``ltm dns cache`` modules.

The resolver, transparent and validating-resolver caches share most of their
properties. This module holds the parameter handling, comparison and REST
logic so that each of the three modules only declares what is specific to it.
"""

from __future__ import absolute_import, division, print_function
__metaclass__ = type

from .bigip import F5RestClient
from .common import F5ModuleError, flatten_boolean, fq_name, transform_name
from .compare import cmp_simple_list, cmp_str_with_none

LOCAL_ZONE_TYPES = [
    'deny', 'refuse', 'static', 'transparent', 'type-transparent', 'redirect',
]
RESPONSE_POLICY_ACTIONS = ['nxdomain', 'walled-garden']
ROTATE_METHODS = ['none', 'query-id']

# Characters that would let user-supplied local zone data break out of the
# surrounding tmsh/shell quoting used by local_zones_tmsh_command() below.
# Legitimate zone names, types and DNS resource record strings never need
# any of these characters.
_TMSH_SHELL_FORBIDDEN_CHARS = ['"', '\\', '`', '$', ';', '\n', '\r']


def is_clear(value):
    """Returns True when a value asks for a property to be removed."""
    return isinstance(value, str) and value in ('', 'none')


def squash(value):
    """Collapses runs of whitespace so equivalent resource records compare equal."""
    return ' '.join(str(value).split())


def format_nameserver(address, port):
    """Formats a forward zone nameserver the way the BIG-IP expects it.

    IPv4 addresses use ``address:port`` and IPv6 addresses use ``address.port``.
    """
    separator = '.' if ':' in str(address) else ':'
    return '{0}{1}{2}'.format(address, separator, port)


def clearable_string(value):
    if value is None:
        return None
    if is_clear(value):
        return ''
    return value


def clearable_fq_name(partition, value):
    # The device always returns app_service fully qualified (for example
    # /Common/foo.app/foo), regardless of how it was set. Without this, a
    # module value that is not already fully qualified never compares equal
    # to the device's value, and the module reports a change on every run.
    if value is None:
        return None
    if is_clear(value):
        return ''
    return fq_name(partition, value)


def _as_list(value):
    if isinstance(value, str):
        return [value]
    return list(value)


def _wants_clear(value):
    return is_clear(value) or value == []


def module_string_list(value, squash_items=False):
    if value is None:
        return None
    if not value or (len(value) == 1 and is_clear(value[0])):
        return ''
    return [squash(x) if squash_items else x for x in value]


def api_string_list(value, squash_items=False):
    if value is None:
        return None
    return [squash(x) if squash_items else x for x in _as_list(value)]


def _require_name(zone, kind):
    if 'name' not in zone:
        raise F5ModuleError(
            "A 'name' key must be provided when specifying a list of {0}.".format(kind)
        )


def _reject_duplicates(names, kind):
    seen = set()
    for name in names:
        if name in seen:
            raise F5ModuleError(
                "The {0} name '{1}' was specified more than once.".format(kind, name)
            )
        seen.add(name)


def module_forward_zones(value):
    if value is None:
        return None
    if _wants_clear(value):
        return ''
    result = []
    for zone in value:
        _require_name(zone, 'forward zones')
        nameservers = []
        for ns in zone.get('nameservers') or []:
            if 'address' not in ns:
                raise F5ModuleError(
                    "An 'address' key must be provided when specifying a list of forward zone nameservers."
                )
            nameservers.append(format_nameserver(ns['address'], ns.get('port') or 53))
        result.append(dict(name=zone['name'], nameservers=sorted(nameservers)))
    _reject_duplicates([_zone_key(x['name']) for x in result], 'forward zone')
    return result


def api_forward_zones(value):
    if value is None:
        return None
    return [
        dict(name=x['name'], nameservers=sorted(y['name'] for y in x.get('nameservers', [])))
        for x in value
    ]


def usable_forward_zones(value):
    if value is None:
        return None
    return [
        dict(name=x['name'], nameservers=[dict(name=y) for y in x.get('nameservers', [])])
        for x in value
    ]


def module_local_zones(value):
    if value is None:
        return None
    if _wants_clear(value):
        return ''
    result = []
    for zone in value:
        _require_name(zone, 'local zones')
        zone_type = zone.get('type')
        if zone_type is not None and zone_type not in LOCAL_ZONE_TYPES:
            raise F5ModuleError(
                "The local zone type must be one of: {0}.".format(', '.join(LOCAL_ZONE_TYPES))
            )
        if zone.get('records') is not None:
            raise F5ModuleError(
                "Resource records of a local zone cannot be set through the REST API. "
                "Remove 'records' from local_zones."
            )
        result.append(dict(name=zone['name'], type=zone_type))
    _reject_duplicates([_zone_key(x['name']) for x in result], 'local zone')
    return result


def api_local_zones(value):
    if value is None:
        return None
    # iControl REST exposes the zone name as tmName, because name is reserved for the item key.
    return [
        dict(name=x['tmName'] if 'tmName' in x else x['name'], type=x.get('type'))
        for x in value
    ]


def usable_local_zones(value):
    if value is None:
        return None
    result = []
    for zone in value:
        item = dict(tmName=zone['name'])
        if zone.get('type') is not None:
            item['type'] = zone['type']
        result.append(item)
    return result


def _assert_safe_for_tmsh_shell_command(value, context):
    # local_zones_tmsh_command() below interpolates this value, unescaped,
    # into a shell command string executed via the device's
    # /mgmt/tm/util/bash endpoint. Reject anything that could be used to
    # break out of the surrounding quotes and inject additional shell/tmsh
    # commands.
    for ch in _TMSH_SHELL_FORBIDDEN_CHARS:
        if ch in value:
            raise F5ModuleError(
                "The {0} {1!r} contains a character ({2!r}) that is not allowed.".format(
                    context, value, ch
                )
            )


def local_zones_tmsh_command(endpoint, resource, partition, zones):
    """Build a tmsh command string that sets ``local-zones`` on the given
    DNS cache resource.

    NOTE: As of BIG-IP 17.5.1, issuing a REST PATCH/PUT with a populated
    (non-empty) ``localZones`` array fails with the device error
    '"replace-all-with" unexpected argument', even though the exact same
    JSON shape is what the device itself returns on GET. This appears to
    be a firmware bug in how the REST layer translates a populated
    localZones array into the underlying tmsh command (which does not
    accept a modify-verb like replace-all-with for this particular
    property, unlike forward-zones/response-policy-zones). Clearing
    localZones to an empty array via REST works fine, so only populated
    writes need this tmsh CLI workaround. Confirmed directly against a
    live BIG-IP 17.5.1 device for all three cache types (resolver,
    transparent, validating-resolver).

    ``zones`` entries may include a ``records`` key, so this helper already
    supports resource records even though, in this change, the module-level
    ``local_zones`` option does not yet accept ``records`` from the user.
    """
    _assert_safe_for_tmsh_shell_command(resource, 'local zone cache resource name')
    _assert_safe_for_tmsh_shell_command(partition, 'local zone cache resource partition')
    parts = []
    for zone in zones:
        _assert_safe_for_tmsh_shell_command(zone['name'], 'local zone name')
        body = ['name', zone['name']]
        if zone.get('type'):
            _assert_safe_for_tmsh_shell_command(zone['type'], 'local zone type')
            body.append('type')
            body.append(zone['type'])
        if zone.get('records'):
            for record in zone['records']:
                _assert_safe_for_tmsh_shell_command(record, 'local zone record')
            quoted = ' '.join('\\"{0}\\"'.format(r) for r in zone['records'])
            body.append('records')
            body.append('add')
            body.append('{{ {0} }}'.format(quoted))
        parts.append('{{ {0} }}'.format(' '.join(body)))
    value = '{{ {0} }}'.format(' '.join(parts))
    return (
        'tmsh modify ltm dns cache {0} /{1}/{2} local-zones {3}'
    ).format(endpoint, partition, resource, value)


def module_response_policy_zones(value, partition):
    if value is None:
        return None
    if _wants_clear(value):
        return ''
    result = []
    for zone in value:
        _require_name(zone, 'response policy zones')
        action = zone.get('action')
        if action is not None and action not in RESPONSE_POLICY_ACTIONS:
            raise F5ModuleError(
                "The response policy zone action must be one of: {0}.".format(
                    ', '.join(RESPONSE_POLICY_ACTIONS)
                )
            )
        result.append(dict(
            name=fq_name(partition, zone['name']),
            action=action,
            walled_garden=zone.get('walled_garden'),
            logs_and_stats_only=flatten_boolean(zone.get('logs_and_stats_only')),
        ))
    _reject_duplicates([x['name'] for x in result], 'response policy zone')
    return result


def api_response_policy_zones(value):
    if value is None:
        return None
    result = []
    for zone in value:
        walled_garden = zone.get('walledGarden')
        # The device returns the partition separately and the name without it.
        name = fq_name(zone['partition'], zone['name']) if zone.get('partition') else zone['name']
        result.append(dict(
            name=name,
            action=zone.get('action'),
            walled_garden=None if walled_garden in (None, 'none') else walled_garden,
            logs_and_stats_only=zone.get('logsAndStatsOnly'),
        ))
    return result


def usable_response_policy_zones(value):
    if value is None:
        return None
    result = []
    for zone in value:
        item = dict(name=zone['name'])
        if zone.get('action') is not None:
            item['action'] = zone['action']
        if zone.get('walled_garden') is not None:
            item['walledGarden'] = zone['walled_garden']
        if zone.get('logs_and_stats_only') is not None:
            item['logsAndStatsOnly'] = zone['logs_and_stats_only']
        result.append(item)
    return result


def _zone_key(name):
    # DNS names are case-insensitive and may or may not carry the trailing dot.
    return str(name).lower().rstrip('.')


def _same_forward_zone(want, have):
    return set(want['nameservers']) == set(have['nameservers'])


def _same_local_zone(want, have):
    return want['type'] is None or want['type'] == have['type']


def _same_response_policy_zone(want, have):
    if want['action'] is not None and want['action'] != have['action']:
        return False
    if want['walled_garden'] is not None and want['walled_garden'] != have['walled_garden']:
        return False
    if want['logs_and_stats_only'] is not None and want['logs_and_stats_only'] != have['logs_and_stats_only']:
        return False
    return True


def compare_zones(want, have, key, same):
    """Compares two lists of zones.

    Returns None when nothing needs to change, an empty list when every zone is to
    be removed, and the wanted list when it differs from the configured one.
    """
    if want is None:
        return None
    if want == '':
        return [] if have else None
    wanted = dict((key(x['name']), x) for x in want)
    current = dict((key(x['name']), x) for x in have or [])
    if set(wanted) != set(current):
        return want
    for name, zone in wanted.items():
        if not same(zone, current[name]):
            return want
    return None


def _bool_property(name):
    return property(lambda self: flatten_boolean(self._values[name]))


class DnsCacheParameters(object):
    """Properties common to every parameter class of a cache module."""

    answer_default_zones = _bool_property('answer_default_zones')
    ignore_cd = _bool_property('ignore_cd')
    prefetch_key = _bool_property('prefetch_key')
    randomize_query_name_case = _bool_property('randomize_query_name_case')
    use_ipv4 = _bool_property('use_ipv4')
    use_ipv6 = _bool_property('use_ipv6')
    use_tcp = _bool_property('use_tcp')
    use_udp = _bool_property('use_udp')

    @property
    def route_domain(self):
        if self._values['route_domain'] is None:
            return None
        return fq_name(self.partition, self._values['route_domain'])


class DnsCacheModuleParameters(DnsCacheParameters):
    @property
    def description(self):
        return clearable_string(self._values['description'])

    @property
    def app_service(self):
        return clearable_fq_name(self.partition, self._values['app_service'])

    @property
    def forward_zones(self):
        return module_forward_zones(self._values['forward_zones'])

    @property
    def local_zones(self):
        return module_local_zones(self._values['local_zones'])

    @property
    def response_policy_zones(self):
        return module_response_policy_zones(self._values['response_policy_zones'], self.partition)

    @property
    def root_hints(self):
        return module_string_list(self._values['root_hints'])

    @property
    def trust_anchors(self):
        return module_string_list(self._values['trust_anchors'], squash_items=True)


class DnsCacheApiParameters(DnsCacheParameters):
    @property
    def forward_zones(self):
        return api_forward_zones(self._values['forward_zones'])

    @property
    def local_zones(self):
        return api_local_zones(self._values['local_zones'])

    @property
    def response_policy_zones(self):
        return api_response_policy_zones(self._values['response_policy_zones'])

    @property
    def root_hints(self):
        return api_string_list(self._values['root_hints'])

    @property
    def trust_anchors(self):
        return api_string_list(self._values['trust_anchors'], squash_items=True)


class DnsCacheUsableChanges(DnsCacheParameters):
    @property
    def forward_zones(self):
        return usable_forward_zones(self._values['forward_zones'])

    @property
    def local_zones(self):
        return usable_local_zones(self._values['local_zones'])

    @property
    def response_policy_zones(self):
        return usable_response_policy_zones(self._values['response_policy_zones'])


class DnsCacheDifference(object):
    def __init__(self, want, have=None):
        self.want = want
        self.have = have

    def compare(self, param):
        try:
            result = getattr(self, param)
            return result
        except AttributeError:
            return self.__default(param)

    def __default(self, param):
        attr1 = getattr(self.want, param)
        try:
            attr2 = getattr(self.have, param)
            if attr1 != attr2:
                return attr1
        except AttributeError:
            return attr1

    @property
    def description(self):
        return cmp_str_with_none(self.want.description, self.have.description)

    @property
    def app_service(self):
        return cmp_str_with_none(self.want.app_service, self.have.app_service)

    @property
    def forward_zones(self):
        return compare_zones(
            self.want.forward_zones, self.have.forward_zones, _zone_key, _same_forward_zone
        )

    @property
    def local_zones(self):
        return compare_zones(
            self.want.local_zones, self.have.local_zones, _zone_key, _same_local_zone
        )

    @property
    def response_policy_zones(self):
        return compare_zones(
            self.want.response_policy_zones, self.have.response_policy_zones,
            str, _same_response_policy_zone
        )

    @property
    def root_hints(self):
        return cmp_simple_list(self.want.root_hints, self.have.root_hints)

    @property
    def trust_anchors(self):
        return cmp_simple_list(self.want.trust_anchors, self.have.trust_anchors)


class DnsCacheManager(object):
    """CRUD logic shared by the cache modules.

    Subclasses set ``endpoint`` (``resolver``, ``transparent`` or
    ``validating-resolver``) and the parameter and change classes.
    """

    endpoint = None
    parameters = None
    module_parameters = None
    api_parameters = None
    usable_changes = None
    reportable_changes = None
    difference = None

    def __init__(self, *args, **kwargs):
        self.module = kwargs.get('module', None)
        self.client = F5RestClient(**self.module.params)
        self.want = self.module_parameters(params=self.module.params)
        self.have = self.api_parameters()
        self.changes = self.usable_changes()

    def _uri(self, named=True):
        uri = "https://{0}:{1}/mgmt/tm/ltm/dns/cache/{2}/".format(
            self.client.provider['server'],
            self.client.provider['server_port'],
            self.endpoint
        )
        if named:
            uri += transform_name(self.want.partition, self.want.name)
        return uri

    def _set_changed_options(self):
        changed = {}
        for key in self.parameters.returnables:
            value = getattr(self.want, key)
            # An empty string asks for a property to be cleared, which a new cache has nothing to do for.
            if value is not None and value != '':
                changed[key] = value
        if changed:
            self.changes = self.usable_changes(params=changed)

    def _update_changed_options(self):
        diff = self.difference(self.want, self.have)
        changed = dict()
        for key in self.parameters.updatables:
            change = diff.compare(key)
            if change is not None:
                changed[key] = change
        if changed:
            self.changes = self.usable_changes(params=changed)
            return True
        return False

    def should_update(self):
        return self._update_changed_options()

    def run(self):
        changed = False
        result = dict()
        state = self.want.state

        if state == "present":
            changed = self.present()
        elif state == "absent":
            changed = self.absent()

        reportable = self.reportable_changes(params=self.changes.to_return())
        result.update(**reportable.to_return())
        result.update(dict(changed=changed))
        self._announce_deprecations(result)
        return result

    def _announce_deprecations(self, result):
        warnings = result.pop('__warnings', [])
        for warning in warnings:
            self.client.module.deprecate(
                msg=warning['msg'],
                version=warning['version']
            )

    def present(self):
        if self.exists():
            return self.update()
        else:
            return self.create()

    def exists(self):
        errors = [401, 403, 409, 500, 501, 502, 503, 504]
        resp = self.client.api.get(self._uri())
        try:
            response = resp.json()
        except ValueError as ex:
            raise F5ModuleError(str(ex))

        if resp.status == 404 or 'code' in response and response['code'] == 404:
            return False
        if resp.status in [200, 201] or 'code' in response and response['code'] in [200, 201]:
            return True

        if resp.status in errors or 'code' in response and response['code'] in errors:
            if 'message' in response:
                raise F5ModuleError(response['message'])
            else:
                raise F5ModuleError(resp.content)

    def update(self):
        self.have = self.read_current_from_device()
        if not self.should_update():
            return False
        if self.module.check_mode:
            return True
        self.update_on_device()
        return True

    def remove(self):
        if self.module.check_mode:
            return True
        self.remove_from_device()
        if self.exists():
            raise F5ModuleError("Failed to delete the resource.")
        return True

    def create(self):
        self._set_changed_options()
        if self.module.check_mode:
            return True
        self.create_on_device()
        return True

    def _extract_local_zones_for_tmsh(self, params):
        # See local_zones_tmsh_command() for why populated localZones must be
        # written via tmsh CLI instead of REST PATCH/PUT on this firmware.
        # An empty list (clearing all local zones) works fine over REST, so
        # it is intentionally left in params untouched in that case.
        zones = params.get('localZones')
        if not zones:
            return None
        del params['localZones']
        return [
            dict(name=z['tmName'], type=z.get('type'), records=z.get('records', []))
            for z in zones
        ]

    def _set_local_zones_via_tmsh(self, zones):
        command = local_zones_tmsh_command(self.endpoint, self.want.name, self.want.partition, zones)
        uri = "https://{0}:{1}/mgmt/tm/util/bash".format(
            self.client.provider['server'],
            self.client.provider['server_port']
        )
        resp = self.client.api.post(uri, json=dict(command='run', utilCmdArgs='-c "{0}"'.format(command)))
        response = self._check(resp)
        result = response.get('commandResult', '')
        if 'Syntax Error' in result or 'error' in result.lower():
            raise F5ModuleError(result)

    def _create_minimal_resource(self):
        resp = self.client.api.post(self._uri(named=False), json=dict(
            name=self.want.name, partition=self.want.partition,
        ))
        self._check(resp)

    def create_on_device(self):
        # NOTE: On creation, local_zones (via tmsh) must be applied BEFORE
        # response_policy_zones (via REST), because the device refuses to
        # create a response_policy_zones entry whose walled_garden refers
        # to a local zone that does not exist yet. Confirmed against a
        # live BIG-IP 17.5.1 device.
        params = self.changes.api_params()
        local_zones = self._extract_local_zones_for_tmsh(params)
        if local_zones:
            self._create_minimal_resource()
            self._set_local_zones_via_tmsh(local_zones)
            if params:
                resp = self.client.api.patch(self._uri(), json=params)
                self._check(resp)
        else:
            params['name'] = self.want.name
            params['partition'] = self.want.partition
            resp = self.client.api.post(self._uri(named=False), json=params)
            self._check(resp)
        return True

    def update_on_device(self):
        # NOTE: On update, response_policy_zones (via REST) must be applied
        # BEFORE local_zones (via tmsh), because the device refuses to
        # remove or retype a local zone that an existing response policy
        # zone still references as its walled_garden. This is the opposite
        # order from create_on_device(), where nothing references the local
        # zones yet. Confirmed against a live BIG-IP 17.5.1 device.
        params = self.changes.api_params()
        local_zones = self._extract_local_zones_for_tmsh(params)
        if params:
            resp = self.client.api.patch(self._uri(), json=params)
            self._check(resp)
        if local_zones:
            self._set_local_zones_via_tmsh(local_zones)
        return True

    def absent(self):
        if self.exists():
            return self.remove()
        return False

    def remove_from_device(self):
        response = self.client.api.delete(self._uri())
        if response.status == 200:
            return True
        raise F5ModuleError(response.content)

    def read_current_from_device(self):
        resp = self.client.api.get(self._uri())
        return self.api_parameters(params=self._check(resp))

    @staticmethod
    def _check(resp):
        try:
            response = resp.json()
        except ValueError as ex:
            raise F5ModuleError(str(ex))

        if resp.status in [200, 201] or 'code' in response and response['code'] in [200, 201]:
            return response
        raise F5ModuleError(resp.content)
