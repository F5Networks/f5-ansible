# -*- coding: utf-8 -*-
#
# Copyright: (c) 2026, F5 Networks Inc.
# GNU General Public License v3.0 (see COPYING or https://www.gnu.org/licenses/gpl-3.0.txt)

from __future__ import (absolute_import, division, print_function)
__metaclass__ = type

import os
import json
import pytest
import runpy
import sys

if sys.version_info < (2, 7):
    pytestmark = pytest.mark.skip("F5 Ansible modules require Python >= 2.7")

from ansible.module_utils import basic
from ansible.module_utils.basic import AnsibleModule

from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_global_settings_load_balancing import (
    ApiParameters, Difference, ModuleParameters, ModuleManager, ReportableChanges, ArgumentSpec, main
)
from ansible_collections.f5networks.f5_modules.plugins.module_utils.common import F5ModuleError
from ansible_collections.f5networks.f5_modules.tests.unit.compat import unittest
from ansible_collections.f5networks.f5_modules.tests.unit.compat.mock import MagicMock, Mock, patch
from ansible_collections.f5networks.f5_modules.tests.unit.modules.utils import set_module_args


fixture_path = os.path.join(os.path.dirname(__file__), 'fixtures')
fixture_data = {}

PROVIDER = dict(server='localhost', password='password', user='admin')
MODULE = 'ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_global_settings_load_balancing'
UTILS = 'ansible_collections.f5networks.f5_modules.plugins.module_utils'
URI = 'https://localhost:443/mgmt/tm/gtm/global-settings/load-balancing'

# The values of the fixture, which is the output of a BIG-IP with the default settings.
DEFAULTS = dict(
    topology_longest_match=True,
    topology_prefer_edns0_client_subnet=False,
    topology_allow_zero_scores=True,
    ignore_path_ttl=False,
    respect_fallback_dependency=False,
    verify_vs_availability=True,
    failure_rcode_response=False,
    failure_rcode='noerror',
    failure_rcode_ttl=0,
    qos_factor_bps=1000000,
    qos_factor_hit_ratio=10000,
    qos_factor_hops=25,
    qos_factor_link_capacity=1,
    qos_factor_packet_rate=10000,
    qos_factor_rtt=10000,
    qos_factor_topology=10,
    qos_factor_vs_capacity=1,
    qos_factor_vs_score=1,
)
CHANGED = dict(
    topology_longest_match=False,
    topology_prefer_edns0_client_subnet=True,
    topology_allow_zero_scores=False,
    ignore_path_ttl=True,
    respect_fallback_dependency=True,
    verify_vs_availability=False,
    failure_rcode_response=True,
    failure_rcode='refused',
    failure_rcode_ttl=30,
    qos_factor_bps=500000,
    qos_factor_hit_ratio=8000,
    qos_factor_hops=50,
    qos_factor_link_capacity=2,
    qos_factor_packet_rate=8000,
    qos_factor_rtt=5000,
    qos_factor_topology=20,
    qos_factor_vs_capacity=2,
    qos_factor_vs_score=3,
)
CHANGED_PAYLOAD = dict(
    topologyLongestMatch='no',
    topologyPreferEdns0ClientSubnet='enabled',
    topologyAllowZeroScores='no',
    ignorePathTtl='yes',
    respectFallbackDependency='yes',
    verifyVsAvailability='no',
    failureRcodeResponse='enabled',
    failureRcode='refused',
    failureRcodeTtl=30,
    qosFactorBps=500000,
    qosFactorHitRatio=8000,
    qosFactorHops=50,
    qosFactorLinkCapacity=2,
    qosFactorPacketRate=8000,
    qosFactorRtt=5000,
    qosFactorTopology=20,
    qosFactorVsCapacity=2,
    qosFactorVsScore=3,
)


def load_fixture(name):
    path = os.path.join(fixture_path, name)

    if path in fixture_data:
        return fixture_data[path]

    with open(path) as f:
        data = f.read()

    try:
        data = json.loads(data)
    except Exception:
        pass

    fixture_data[path] = data
    return data


class FakeResponse(object):
    def __init__(self, status=200, body=None, raises=False):
        self.status = status
        self.content = body
        self._body = body if body is not None else {}
        self._raises = raises

    def json(self):
        if self._raises:
            raise ValueError('no json')
        return self._body


class TestParameters(unittest.TestCase):
    def test_api_parameters(self):
        p = ApiParameters(params=load_fixture('load_gtm_global_settings_load_balancing.json'))
        for option, value in DEFAULTS.items():
            assert getattr(p, option) == value, option

    def test_api_parameters_with_changed_flags(self):
        p = ApiParameters(params=dict(
            topologyLongestMatch='no', topologyPreferEdns0ClientSubnet='enabled', failureRcodeResponse='enabled',
        ))
        assert p.topology_longest_match is False
        assert p.topology_prefer_edns0_client_subnet is True
        assert p.failure_rcode_response is True

    def test_api_parameters_unset(self):
        p = ApiParameters(params=dict())
        assert p.topology_longest_match is None
        assert p.qos_factor_topology is None

    def test_module_parameters(self):
        p = ModuleParameters(params=CHANGED)
        for option, value in CHANGED.items():
            assert getattr(p, option) == value, option

    def test_argument_spec(self):
        spec = ArgumentSpec().argument_spec
        assert spec['failure_rcode']['choices'] == ['noerror', 'formerr', 'servfail', 'nxdomain', 'notimpl', 'refused']
        assert spec['topology_longest_match']['type'] == 'bool'
        assert spec['qos_factor_topology']['type'] == 'int'
        assert len(set(spec) - set(['provider'])) >= 18

    def test_difference(self):
        have = ApiParameters(params=load_fixture('load_gtm_global_settings_load_balancing.json'))
        diff = Difference(ModuleParameters(params=dict(topology_longest_match=True, qos_factor_rtt=1)), have)
        assert diff.compare('topology_longest_match') is None
        assert diff.compare('qos_factor_rtt') == 1
        assert diff.compare('failure_rcode') is None

    def test_reportable_changes_keep_booleans(self):
        assert ReportableChanges(params=dict(topology_longest_match=False, qos_factor_rtt=5)).to_return() == dict(
            topology_longest_match=False, qos_factor_rtt=5,
        )


class TestManager(unittest.TestCase):
    def setUp(self):
        self.spec = ArgumentSpec()
        self.provisioned = Mock(return_value=True)
        self.patchers = [
            patch.object(basic, '_ANSIBLE_PROFILE', 'legacy', create=True),
            patch(MODULE + '.tmos_version'),
            patch(MODULE + '.send_teem'),
            patch(MODULE + '.module_provisioned', self.provisioned),
        ]
        for p in self.patchers:
            p.start()

    def tearDown(self):
        for p in self.patchers:
            p.stop()

    def manager(self, **args):
        set_module_args(dict(provider=PROVIDER, **args))
        module = AnsibleModule(
            argument_spec=self.spec.argument_spec,
            supports_check_mode=self.spec.supports_check_mode,
        )
        mm = ModuleManager(module=module)
        mm.client = Mock(provider=dict(server='localhost', server_port=443))
        mm.client.api.get = Mock(return_value=FakeResponse(200, load_fixture('load_gtm_global_settings_load_balancing.json')))
        mm.client.api.patch = Mock(return_value=FakeResponse(200, {}))
        return mm

    def test_idempotent_when_the_device_matches(self):
        mm = self.manager(**DEFAULTS)

        results = mm.exec_module()

        assert results['changed'] is False
        mm.client.api.patch.assert_not_called()

    def test_nothing_specified_changes_nothing(self):
        mm = self.manager()

        assert mm.exec_module()['changed'] is False
        mm.client.api.patch.assert_not_called()

    def test_update_sends_every_property(self):
        mm = self.manager(**CHANGED)

        results = mm.exec_module()

        assert results['changed'] is True
        assert mm.client.api.patch.call_args[0][0] == URI
        assert mm.client.api.patch.call_args[1]['json'] == CHANGED_PAYLOAD
        for option, value in CHANGED.items():
            assert results[option] == value, option

    def test_update_sends_only_the_changes(self):
        mm = self.manager(topology_longest_match=False, ignore_path_ttl=False, qos_factor_topology=20)

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.patch.call_args[1]['json'] == dict(topologyLongestMatch='no', qosFactorTopology=20)

    def test_update_check_mode_does_not_write(self):
        mm = self.manager(_ansible_check_mode=True, **CHANGED)

        results = mm.exec_module()

        assert results['changed'] is True
        assert results['topology_longest_match'] is False
        mm.client.api.patch.assert_not_called()

    def test_gtm_must_be_provisioned(self):
        self.provisioned.return_value = False
        mm = self.manager(topology_longest_match=False)

        with pytest.raises(F5ModuleError, match='GTM must be provisioned'):
            mm.exec_module()
        mm.client.api.get.assert_not_called()

    def test_read_current_from_device_errors(self):
        mm = self.manager()
        mm.client.api.get = Mock(return_value=FakeResponse(400, dict(message='bad')))
        with pytest.raises(F5ModuleError):
            mm.read_current_from_device()
        mm.client.api.get = Mock(return_value=FakeResponse(200, raises=True))
        with pytest.raises(F5ModuleError, match='no json'):
            mm.read_current_from_device()
        mm.client.api.get = Mock(return_value=FakeResponse(200, dict(code=200)))
        assert isinstance(mm.read_current_from_device(), ApiParameters)

    def test_update_on_device_errors(self):
        mm = self.manager(topology_longest_match=False)
        mm.client.api.patch = Mock(return_value=FakeResponse(400, dict(message='bad')))
        with pytest.raises(F5ModuleError):
            mm.exec_module()
        mm.client.api.patch = Mock(return_value=FakeResponse(200, raises=True))
        with pytest.raises(F5ModuleError, match='no json'):
            mm.update_on_device()
        mm.client.api.patch = Mock(return_value=FakeResponse(500, dict(code=201)))
        assert mm.update_on_device() is True

    def test_deprecation_warnings_are_announced(self):
        mm = self.manager()
        mm.client.module = Mock()
        mm._announce_deprecations({'__warnings': [dict(msg='old', version='9.9')]})
        mm.client.module.deprecate.assert_called_once_with(msg='old', version='9.9')

    def test_main_exits_with_results(self):
        set_module_args(dict(provider=PROVIDER))
        with patch.object(ModuleManager, 'exec_module', return_value={'changed': False}):
            with pytest.raises(SystemExit):
                main()

    def test_main_fails_on_module_error(self):
        set_module_args(dict(provider=PROVIDER))
        with patch.object(ModuleManager, 'exec_module', side_effect=F5ModuleError('device said no')):
            with patch.object(AnsibleModule, 'fail_json', side_effect=SystemExit(1)) as fail_json:
                with pytest.raises(SystemExit):
                    main()
        fail_json.assert_called_once_with(msg='device said no')

    @pytest.mark.filterwarnings('ignore::RuntimeWarning')
    def test_module_runs_as_a_script(self):
        set_module_args(dict(provider=PROVIDER, topology_longest_match=True))
        client = MagicMock()
        client.api.get.return_value = FakeResponse(200, load_fixture('load_gtm_global_settings_load_balancing.json'))
        with patch(UTILS + '.bigip.F5RestClient', return_value=client):
            with patch(UTILS + '.icontrol.tmos_version'), patch(UTILS + '.teem.send_teem'):
                with patch(UTILS + '.icontrol.module_provisioned', return_value=True):
                    with pytest.raises(SystemExit):
                        runpy.run_module(MODULE, run_name='__main__')
