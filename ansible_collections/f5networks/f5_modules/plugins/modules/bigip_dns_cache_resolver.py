#!/usr/bin/python
# -*- coding: utf-8 -*-
#
# Copyright: (c) 2018, F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import absolute_import, division, print_function
__metaclass__ = type


DOCUMENTATION = r'''
---
module: bigip_dns_cache_resolver
short_description: Manage DNS resolver cache configuration on a BIG-IP
description:
  - Manage the DNS resolver cache configuration on BIG-IP devices.
version_added: "1.0.0"
options:
  name:
    description:
      - Specifies the name of the cache.
    type: str
    required: True
  description:
    description:
      - Specifies a user-defined description of the cache.
      - To remove the description, specify an empty string or C(none).
    type: str
    version_added: "1.43.0"
  app_service:
    description:
      - Specifies the name of the application service to which the cache belongs.
      - If the name is not fully qualified, the module uses C(partition).
      - If the C(strict-updates) option is enabled on the application service that owns
        the cache, only that application service can modify or delete the cache.
      - To remove the cache from its application service, specify an empty string
        or C(none).
    type: str
    version_added: "1.43.0"
  allowed_query_time:
    description:
      - Specifies the time, in milliseconds, that a query can stay in the queue before a new
        query replaces it, when the number of concurrent distinct queries exceeds the
        C(max_concurrent_queries) limit.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(200).
    type: int
    version_added: "1.43.0"
  answer_default_zones:
    description:
      - Specifies whether the system answers DNS queries for the default
        zones localhost, reverse 127.0.0.1 and ::1, and AS112.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(false).
    type: bool
  forward_zones:
    description:
      - Forward zones associated with the cache.
      - To remove all forward zones, specify an empty list, an empty string, or C(none).
    suboptions:
      name:
        description:
          - Specifies an FQDN for the forward zone.
        type: str
      nameservers:
        description:
          - Specifies the IP address and service port of a recursive
            nameserver that answers DNS queries for the zone when the
            response cannot be found in the DNS cache.
        type: list
        elements: dict
        suboptions:
          address:
            description:
              - Address of recursive nameserver.
              - Both IPv4 and IPv6 addresses are supported.
            type: str
          port:
            description:
              - Port of recursive nameserver.
              - When specifying new nameservers, if this value is not provided, the
                default is C(53).
            type: int
    type: raw
  local_zones:
    description:
      - Zones for which the cache gives authoritative answers.
      - This is intended for small, simple authoritative data configurations.
      - Records are applied through the BIG-IP bash utility and tmsh because the REST API does not
        accept them. The provider account must have permission to use this utility.
      - When a zone is retained and C(records) is omitted, its existing records are preserved.
      - The tmsh path accepts ASCII letters, digits, C(_), C(.), C(-), C(/), and C(:) in cache
        and partition names, and ASCII letters, digits, C(_), C(.), and C(-) in zone names.
      - To remove all local zones, specify an empty list, an empty string, or C(none).
    suboptions:
      name:
        description:
          - Specifies the fully qualified name of the zone. It should be the apex of the zone.
        type: str
      type:
        description:
          - Specifies how a query that does not match a record in the zone is handled.
          - When C(deny), the query is dropped.
          - When C(refuse), a REFUSED response is sent.
          - When C(static), a NODATA or NXDOMAIN response is sent.
          - When C(transparent), regular cache operation is performed, except for names that
            would result in NODATA.
          - When C(type-transparent), the behavior is the same as C(transparent), but NODATA
            is not returned.
          - When C(redirect), queries for names beneath the zone are answered with the
            records of the zone.
          - When creating a new zone, if this value is not specified, the default is C(transparent).
        type: str
        choices:
          - deny
          - refuse
          - static
          - transparent
          - type-transparent
          - redirect
      records:
        description:
          - Fully specified resource records, including name, TTL, class, type, and data.
          - 'Each record accepts ASCII letters, digits, spaces, and C(_ . / : + @ % = -).'
          - To remove all records from this zone, specify an empty list, an empty string, or C(none).
        type: raw
    type: raw
    version_added: "1.43.0"
  max_concurrent_queries:
    description:
      - Specifies the maximum number of concurrent distinct queries the resolver uses. A query
        is identified by its name, type, and class.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(1024).
    type: int
    version_added: "1.43.0"
  max_concurrent_tcp:
    description:
      - Specifies the maximum number of concurrent TCP flows the resolver uses.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(20).
    type: int
    version_added: "1.43.0"
  max_concurrent_udp:
    description:
      - Specifies the maximum number of concurrent UDP flows the resolver uses.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(8192).
    type: int
    version_added: "1.43.0"
  msg_cache_size:
    description:
      - Specifies the maximum size, in bytes, of the DNS message cache.
      - The value applies to each TMM process, so a platform with several TMMs uses
        that amount of memory for each of them.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(1048576).
    type: int
    version_added: "1.43.0"
  nameserver_cache_count:
    description:
      - Specifies the maximum number of DNS nameservers for which the system caches
        connection and capability data.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(16536).
    type: int
    version_added: "1.43.0"
  nameserver_min_rtt:
    description:
      - Specifies the C(nameserver-min-rtt) setting of the cache, as an integer.
      - F5 lists this property in the BIG-IP documentation without describing it or its default
        value, so see the documentation for your BIG-IP version.
    type: int
    version_added: "1.43.0"
  nameserver_ttl:
    description:
      - Specifies the time to live, in seconds, of the DNS nameservers in the cache.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(900).
    type: int
    version_added: "1.43.0"
  randomize_query_name_case:
    description:
      - When C(true), the resolver randomizes the case of query names.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(true).
    type: bool
    version_added: "1.43.0"
  response_policy_zones:
    description:
      - Response policy zones used by the cache.
      - Only a DNS Express zone that is configured as a response policy zone can be used.
      - The zone must receive a successful transfer from its authoritative server before its
        policy records can be used.
      - The BIG-IP currently allows only a single response policy zone per cache.
      - To remove all response policy zones, specify an empty list, an empty string,
        or C(none).
    suboptions:
      name:
        description:
          - Specifies the name of the response policy zone.
        type: str
      action:
        description:
          - Specifies the action to take when a query matches the zone.
          - When C(nxdomain), an NXDOMAIN response is sent to the client.
          - When C(walled-garden), the response contains a CNAME to the walled garden zone.
          - When creating a new response policy zone, if this value is not specified, the
            default is C(nxdomain).
        type: str
        choices:
          - nxdomain
          - walled-garden
      walled_garden:
        description:
          - Specifies the name of a local zone of this cache that contains the A or AAAA
            records used in the response.
          - Use the local zone name without a partition prefix.
          - Used when C(action) is C(walled-garden).
          - Cannot be specified when C(action) is C(nxdomain).
        type: str
      logs_and_stats_only:
        description:
          - When C(true), the action is not enforced, but the logs and statistics are updated
            as if it were.
        type: bool
    type: raw
    version_added: "1.43.0"
  root_hints:
    description:
      - Specifies the IP addresses of the DNS servers the system considers authoritative
        for the DNS root.
      - When you specify root hints, the system no longer uses the default root nameservers
        published by InterNIC.
      - To go back to the default root nameservers, specify an empty list or C(none).
    type: list
    elements: str
    version_added: "1.43.0"
  route_domain:
    description:
      - Specifies the route domain the resolver uses for outbound traffic.
    type: str
  rrset_cache_size:
    description:
      - Specifies the maximum size, in bytes, of the resource record set cache.
      - The value applies to each TMM process, so a platform with several TMMs uses
        that amount of memory for each of them.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(10485760).
    type: int
    version_added: "1.43.0"
  rrset_rotate:
    description:
      - Specifies the method used to rotate the resource records of cached responses.
      - When C(none), the order of the resource records is not modified.
      - When C(query-id), the order of the resource records depends on the query ID of the client.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(none).
    type: str
    choices:
      - none
      - query-id
    version_added: "1.43.0"
  unwanted_query_reply_threshold:
    description:
      - Specifies the number of unsolicited replies that triggers an SNMP trap and a log
        message. The system always rejects unsolicited replies.
      - A value of C(0) turns the alert off.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(0).
    type: int
    version_added: "1.43.0"
  use_ipv4:
    description:
      - When C(true), the resolver sends DNS queries to IPv4 addresses.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(true).
    type: bool
    version_added: "1.43.0"
  use_ipv6:
    description:
      - When C(true), the resolver sends DNS queries to IPv6 addresses.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(true).
    type: bool
    version_added: "1.43.0"
  use_tcp:
    description:
      - When C(true), the resolver can send queries over TCP.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(true).
    type: bool
    version_added: "1.43.0"
  use_udp:
    description:
      - When C(true), the resolver can send queries over UDP.
      - When creating a new cache resolver, if this parameter is not specified, the
        default is C(true).
    type: bool
    version_added: "1.43.0"
  state:
    description:
      - When C(present), ensures the resource exists.
      - When C(absent), ensures the resource is removed.
    type: str
    choices:
      - present
      - absent
    default: present
  partition:
    description:
      - Device partition to manage resources on.
    type: str
    default: Common
extends_documentation_fragment: f5networks.f5_modules.f5
author:
  - Tim Rupp (@caphrim007)
'''

EXAMPLES = r'''
- name: Configure an authoritative server for an RPZ feed
  bigip_dns_nameserver:
    name: rpz_source
    address: 192.0.2.53
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Configure an RPZ feed from the authoritative server
  bigip_dns_zone:
    name: tracking_rpz
    dns_express:
      enabled: true
      server: rpz_source
      response_policy: true
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Create a DNS resolver cache
  bigip_dns_cache_resolver:
    name: foo
    answer_default_zones: true
    forward_zones:
      - name: foo.bar.com
        nameservers:
          - address: 1.2.3.4
            port: 53
          - address: 5.6.7.8
    route_domain: 0
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Create a DNS resolver cache that sets every available property
  bigip_dns_cache_resolver:
    name: full_resolver
    description: Recursive resolver for the data center
    allowed_query_time: 300
    answer_default_zones: true
    max_concurrent_queries: 2048
    max_concurrent_tcp: 40
    max_concurrent_udp: 16384
    msg_cache_size: 2097152
    nameserver_cache_count: 20000
    nameserver_min_rtt: 100
    nameserver_ttl: 1200
    randomize_query_name_case: false
    rrset_cache_size: 20971520
    rrset_rotate: query-id
    unwanted_query_reply_threshold: 1000000
    use_ipv4: true
    use_ipv6: false
    use_tcp: true
    use_udp: true
    root_hints:
      - 198.41.0.4
      - 199.9.14.201
    forward_zones:
      - name: external.example.com
        nameservers:
          - address: 8.8.8.8
          - address: 8.8.4.4
            port: 53
    local_zones:
      - name: internal.example.net
        type: static
      - name: landing.example.net
        type: transparent
        records:
          - landing.example.net. 300 IN A 192.0.2.10
    response_policy_zones:
      - name: tracking_rpz
        action: walled-garden
        walled_garden: landing.example.net
        logs_and_stats_only: true
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Change the cache sizes and remove the description
  bigip_dns_cache_resolver:
    name: full_resolver
    msg_cache_size: 4194304
    rrset_cache_size: 41943040
    description: none
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Remove all local zones, response policy zones, and root hints
  bigip_dns_cache_resolver:
    name: full_resolver
    local_zones: none
    response_policy_zones: none
    root_hints: none
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost

- name: Remove a DNS resolver cache
  bigip_dns_cache_resolver:
    name: full_resolver
    state: absent
    provider:
      password: secret
      server: lb.mydomain.com
      user: admin
  delegate_to: localhost
'''

RETURN = r'''
description:
  description: The description of the cache.
  returned: changed
  type: str
  sample: Recursive resolver for the data center
app_service:
  description: The application service to which the cache belongs.
  returned: changed
  type: str
  sample: /Common/good_service.app/good_service
allowed_query_time:
  description: The time, in milliseconds, a query can stay in the queue.
  returned: changed
  type: int
  sample: 300
answer_default_zones:
  description: Whether the cache answers queries for the default zones, as C(yes) or C(no).
  returned: changed
  type: str
  sample: 'yes'
forward_zones:
  description: The forward zones of the cache.
  returned: changed
  type: list
  sample: [{'name': 'foo.bar.com', 'nameservers': [{'name': '1.2.3.4:53'}]}]
local_zones:
  description: The local zones of the cache.
  returned: changed
  type: list
  sample: [{'tmName': 'internal.example.net', 'type': 'static', 'records': ['internal.example.net. 60 IN A 192.0.2.10']}]
max_concurrent_queries:
  description: The maximum number of concurrent distinct queries.
  returned: changed
  type: int
  sample: 2048
max_concurrent_tcp:
  description: The maximum number of concurrent TCP flows.
  returned: changed
  type: int
  sample: 40
max_concurrent_udp:
  description: The maximum number of concurrent UDP flows.
  returned: changed
  type: int
  sample: 16384
msg_cache_size:
  description: The maximum size, in bytes, of the DNS message cache.
  returned: changed
  type: int
  sample: 2097152
nameserver_cache_count:
  description: The maximum number of DNS nameservers for which data is cached.
  returned: changed
  type: int
  sample: 20000
nameserver_min_rtt:
  description: The C(nameserver-min-rtt) setting of the cache.
  returned: changed
  type: int
  sample: 100
nameserver_ttl:
  description: The time to live, in seconds, of the DNS nameservers in the cache.
  returned: changed
  type: int
  sample: 1200
randomize_query_name_case:
  description: Whether the resolver randomizes the case of query names, as C(yes) or C(no).
  returned: changed
  type: str
  sample: 'no'
response_policy_zones:
  description: The response policy zones of the cache.
  returned: changed
  type: list
  sample: [{'name': '/Common/blocklist_rpz', 'action': 'nxdomain'}]
root_hints:
  description: The IP addresses of the root nameservers.
  returned: changed
  type: list
  sample: ['198.41.0.4', '199.9.14.201']
route_domain:
  description: The route domain the resolver uses for outbound traffic.
  returned: changed
  type: str
  sample: /Common/0
rrset_cache_size:
  description: The maximum size, in bytes, of the resource record set cache.
  returned: changed
  type: int
  sample: 20971520
rrset_rotate:
  description: The method used to rotate the resource records of cached responses.
  returned: changed
  type: str
  sample: query-id
unwanted_query_reply_threshold:
  description: The number of unsolicited replies that triggers an alert.
  returned: changed
  type: int
  sample: 1000000
use_ipv4:
  description: Whether the resolver sends queries to IPv4 addresses, as C(yes) or C(no).
  returned: changed
  type: str
  sample: 'yes'
use_ipv6:
  description: Whether the resolver sends queries to IPv6 addresses, as C(yes) or C(no).
  returned: changed
  type: str
  sample: 'no'
use_tcp:
  description: Whether the resolver can send queries over TCP, as C(yes) or C(no).
  returned: changed
  type: str
  sample: 'yes'
use_udp:
  description: Whether the resolver can send queries over UDP, as C(yes) or C(no).
  returned: changed
  type: str
  sample: 'yes'
'''
from datetime import datetime
from ansible.module_utils.basic import (
    AnsibleModule, env_fallback
)

from ..module_utils.common import (
    F5ModuleError, AnsibleF5Parameters, f5_argument_spec
)
from ..module_utils.dns_cache import (
    DnsCacheApiParameters, DnsCacheDifference, DnsCacheManager, DnsCacheModuleParameters,
    DnsCacheUsableChanges, LOCAL_ZONE_TYPES, RESPONSE_POLICY_ACTIONS, ROTATE_METHODS
)
from ..module_utils.icontrol import tmos_version
from ..module_utils.teem import send_teem


class Parameters(AnsibleF5Parameters):
    api_map = {
        'allowedQueryTime': 'allowed_query_time',
        'answerDefaultZones': 'answer_default_zones',
        'appService': 'app_service',
        'forwardZones': 'forward_zones',
        'localZones': 'local_zones',
        'maxConcurrentQueries': 'max_concurrent_queries',
        'maxConcurrentTcp': 'max_concurrent_tcp',
        'maxConcurrentUdp': 'max_concurrent_udp',
        'msgCacheSize': 'msg_cache_size',
        'nameserverCacheCount': 'nameserver_cache_count',
        'nameserverMinRtt': 'nameserver_min_rtt',
        'nameserverTtl': 'nameserver_ttl',
        'randomizeQueryNameCase': 'randomize_query_name_case',
        'responsePolicyZones': 'response_policy_zones',
        'rootHints': 'root_hints',
        'routeDomain': 'route_domain',
        'rrsetCacheSize': 'rrset_cache_size',
        'rrsetRotate': 'rrset_rotate',
        'unwantedQueryReplyThreshold': 'unwanted_query_reply_threshold',
        'useIpv4': 'use_ipv4',
        'useIpv6': 'use_ipv6',
        'useTcp': 'use_tcp',
        'useUdp': 'use_udp',
    }

    api_attributes = [
        'allowedQueryTime',
        'answerDefaultZones',
        'appService',
        'description',
        'forwardZones',
        'localZones',
        'maxConcurrentQueries',
        'maxConcurrentTcp',
        'maxConcurrentUdp',
        'msgCacheSize',
        'nameserverCacheCount',
        'nameserverMinRtt',
        'nameserverTtl',
        'randomizeQueryNameCase',
        'responsePolicyZones',
        'rootHints',
        'routeDomain',
        'rrsetCacheSize',
        'rrsetRotate',
        'unwantedQueryReplyThreshold',
        'useIpv4',
        'useIpv6',
        'useTcp',
        'useUdp',
    ]

    returnables = [
        'allowed_query_time',
        'answer_default_zones',
        'app_service',
        'description',
        'forward_zones',
        'local_zones',
        'max_concurrent_queries',
        'max_concurrent_tcp',
        'max_concurrent_udp',
        'msg_cache_size',
        'nameserver_cache_count',
        'nameserver_min_rtt',
        'nameserver_ttl',
        'randomize_query_name_case',
        'response_policy_zones',
        'root_hints',
        'route_domain',
        'rrset_cache_size',
        'rrset_rotate',
        'unwanted_query_reply_threshold',
        'use_ipv4',
        'use_ipv6',
        'use_tcp',
        'use_udp',
    ]

    updatables = list(returnables)


class ApiParameters(DnsCacheApiParameters, Parameters):
    pass


class ModuleParameters(DnsCacheModuleParameters, Parameters):
    pass


class Changes(Parameters):
    def to_return(self):
        result = {}
        for returnable in self.returnables:
            result[returnable] = getattr(self, returnable)
        return self._filter_params(result)


class UsableChanges(DnsCacheUsableChanges, Changes):
    pass


class ReportableChanges(Changes):
    pass


class Difference(DnsCacheDifference):
    pass


class ModuleManager(DnsCacheManager):
    endpoint = 'resolver'
    parameters = Parameters
    module_parameters = ModuleParameters
    api_parameters = ApiParameters
    usable_changes = UsableChanges
    reportable_changes = ReportableChanges
    difference = Difference

    def exec_module(self):
        start = datetime.now().isoformat()
        version = tmos_version(self.client)
        result = self.run()
        send_teem(start, self.client, self.module, version)
        return result


class ArgumentSpec(object):
    def __init__(self):
        self.supports_check_mode = True
        argument_spec = dict(
            name=dict(required=True),
            description=dict(),
            app_service=dict(),
            allowed_query_time=dict(type='int'),
            answer_default_zones=dict(type='bool'),
            forward_zones=dict(
                type='raw',
                options=dict(
                    name=dict(),
                    nameservers=dict(
                        type='list',
                        elements='dict',
                        options=dict(
                            address=dict(),
                            port=dict(type='int')
                        )
                    )
                )
            ),
            local_zones=dict(
                type='raw',
                options=dict(
                    name=dict(),
                    type=dict(choices=LOCAL_ZONE_TYPES),
                    records=dict(type='raw')
                )
            ),
            max_concurrent_queries=dict(type='int'),
            max_concurrent_tcp=dict(type='int'),
            max_concurrent_udp=dict(type='int'),
            msg_cache_size=dict(type='int'),
            nameserver_cache_count=dict(type='int'),
            nameserver_min_rtt=dict(type='int'),
            nameserver_ttl=dict(type='int'),
            randomize_query_name_case=dict(type='bool'),
            response_policy_zones=dict(
                type='raw',
                options=dict(
                    name=dict(),
                    action=dict(choices=RESPONSE_POLICY_ACTIONS),
                    walled_garden=dict(),
                    logs_and_stats_only=dict(type='bool')
                )
            ),
            root_hints=dict(type='list', elements='str'),
            route_domain=dict(),
            rrset_cache_size=dict(type='int'),
            rrset_rotate=dict(choices=ROTATE_METHODS),
            unwanted_query_reply_threshold=dict(type='int'),
            use_ipv4=dict(type='bool'),
            use_ipv6=dict(type='bool'),
            use_tcp=dict(type='bool'),
            use_udp=dict(type='bool'),
            state=dict(
                default='present',
                choices=['present', 'absent']
            ),
            partition=dict(
                default='Common',
                fallback=(env_fallback, ['F5_PARTITION'])
            )
        )
        self.argument_spec = {}
        self.argument_spec.update(f5_argument_spec)
        self.argument_spec.update(argument_spec)


def main():
    spec = ArgumentSpec()

    module = AnsibleModule(
        argument_spec=spec.argument_spec,
        supports_check_mode=spec.supports_check_mode,
    )

    try:
        mm = ModuleManager(module=module)
        results = mm.exec_module()
        module.exit_json(**results)
    except F5ModuleError as ex:
        module.fail_json(msg=str(ex))


if __name__ == '__main__':
    main()
