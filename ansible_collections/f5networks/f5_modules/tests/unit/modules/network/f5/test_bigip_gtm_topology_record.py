# -*- coding: utf-8 -*-
#
# Copyright: (c) 2018, F5 Networks Inc.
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

from ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_record import (
    ApiParameters, Difference, ModuleParameters, ModuleManager, ReportableChanges, ArgumentSpec, main
)
from ansible_collections.f5networks.f5_modules.plugins.module_utils.common import F5ModuleError
from ansible_collections.f5networks.f5_modules.tests.unit.compat import unittest
from ansible_collections.f5networks.f5_modules.tests.unit.compat.mock import MagicMock, Mock, patch
from ansible_collections.f5networks.f5_modules.tests.unit.modules.utils import set_module_args


fixture_path = os.path.join(os.path.dirname(__file__), 'fixtures')
fixture_data = {}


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


class TestParameters(unittest.TestCase):
    def test_module_parameters(self):
        args = dict(
            source=dict(
                subnet='192.168.1.0/24',
                negate=True
            ),
            destination=dict(
                region='Foobar',
            ),
            weight=10
        )

        p = ModuleParameters(params=args)
        assert p.name == 'ldns: not subnet 192.168.1.0/24 server: region /Common/Foobar'
        assert p.weight == 10

    def test_api_parameters(self):
        args = dict(
            source=dict(
                subnet='192.168.1.0/24',
                negate=True
            ),
            destination=dict(
                region='Foobar',
            ),
            score=10
        )

        p = ApiParameters(params=args)
        assert p.weight == 10


class TestManager(unittest.TestCase):

    def setUp(self):
        self.spec = ArgumentSpec()
        self.p1 = patch.object(basic, '_ANSIBLE_PROFILE', 'legacy', create=True)
        self.p2 = patch('ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_record.tmos_version')
        self.p3 = patch('ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_record.send_teem')
        self.p1.start()
        self.m2 = self.p2.start()
        self.m2.return_value = '14.1.0'
        self.m3 = self.p3.start()
        self.m3.return_value = True

    def tearDown(self):
        self.p1.stop()
        self.p2.stop()
        self.p3.stop()

    def test_create_topology_record(self, *args):
        set_module_args(dict(
            source=dict(
                subnet='192.168.1.0/24',
                negate=True
            ),
            destination=dict(
                region='Foobar',
            ),
            weight=10,
            provider=dict(
                server='localhost',
                password='password',
                user='admin'
            )
        ))

        module = AnsibleModule(
            argument_spec=self.spec.argument_spec,
            supports_check_mode=self.spec.supports_check_mode
        )

        # Override methods in the specific type of manager
        mm = ModuleManager(module=module)
        mm.exists = Mock(side_effect=[False, True])
        mm.create_on_device = Mock(return_value=True)

        results = mm.exec_module()

        assert results['changed'] is True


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


PROVIDER = dict(server='localhost', password='password', user='admin')
MODULE = 'ansible_collections.f5networks.f5_modules.plugins.modules.bigip_gtm_topology_record'
UTILS = 'ansible_collections.f5networks.f5_modules.plugins.module_utils'
URI = 'https://localhost:443/mgmt/tm/gtm/topology/'
NAME = 'ldns: country US server: datacenter /Common/east-dc'
ITEM_URI = URI + 'ldns:%20country%20US%20server:%20datacenter%20~Common~east-dc'
SETTINGS_URI = 'https://localhost:443/mgmt/tm/gtm/global-settings/load-balancing'

ARGS = dict(
    source=dict(country='US'),
    destination=dict(datacenter='east-dc'),
    weight=100,
    description='Send US to east',
    order=1,
    app_service='/Common/dns.app/dns',
)
DEVICE = dict(
    name=NAME, fullPath=NAME, description='Send US to east', order=1, score=100,
    appService='/Common/dns.app/dns',
)


class TestRecordParameters(unittest.TestCase):
    def source(self, **options):
        return ModuleParameters(params=dict(partition='Common', source=options)).source

    def destination(self, **options):
        return ModuleParameters(params=dict(partition='Common', destination=options)).destination

    def test_source_options(self):
        assert self.source(negate=True, subnet='10.0.0.0/8') == 'ldns: not subnet 10.0.0.0/8'
        assert self.source(negate=False, region='Foo') == 'ldns: region /Common/Foo'
        assert self.source(continent='Europe') == 'ldns: continent EU'
        assert self.source(continent='Elsewhere') == 'ldns: continent Elsewhere'
        assert self.source(country='United States') == 'ldns: country US'
        assert self.source(country='US', state='North Carolina') == 'ldns: state US/North Carolina'
        assert self.source(isp='AOL') == 'ldns: isp /Common/AOL'
        assert self.source(geo_isp='Foo') == 'ldns: geoip-isp Foo'

    def test_destination_options(self):
        assert self.destination(negate=True, subnet='10.0.0.0/8') == 'server: not subnet 10.0.0.0/8'
        assert self.destination(negate=None, region='Foo') == 'server: region /Common/Foo'
        assert self.destination(continent='Europe') == 'server: continent EU'
        assert self.destination(country='United States') == 'server: country US'
        assert self.destination(country='US', state='North Carolina') == 'server: state US/North Carolina'
        assert self.destination(isp='AOL') == 'server: isp /Common/AOL'
        assert self.destination(geo_isp='Foo') == 'server: geoip-isp Foo'
        assert self.destination(pool='web') == 'server: pool /Common/web'
        assert self.destination(datacenter='east-dc') == 'server: datacenter /Common/east-dc'

    def test_state_requires_a_country(self):
        with pytest.raises(F5ModuleError, match='Country needs to be provided'):
            self.source(state='North Carolina')
        with pytest.raises(F5ModuleError, match='Country needs to be provided'):
            self.destination(state='North Carolina')

    def test_invalid_subnet_raises(self):
        with pytest.raises(F5ModuleError, match='not a valid subnet'):
            self.source(subnet='not-a-subnet')
        with pytest.raises(F5ModuleError, match='not a valid subnet'):
            self.destination(subnet='not-a-subnet')

    def test_weight_range(self):
        assert ModuleParameters(params=dict(weight=0)).weight == 0
        assert ModuleParameters(params=dict()).weight is None
        for weight in (-1, 4294967296):
            with pytest.raises(F5ModuleError, match='weight must be in range'):
                ModuleParameters(params=dict(weight=weight)).weight

    def test_order(self):
        assert ModuleParameters(params=dict(order=3)).order == 3
        assert ModuleParameters(params=dict()).order is None
        with pytest.raises(F5ModuleError, match='order must be 1 or greater'):
            ModuleParameters(params=dict(order=0)).order

    def test_description_and_app_service_clearing(self):
        for name in ('description', 'app_service'):
            assert getattr(ModuleParameters(params={name: 'text'}), name) == 'text'
            assert getattr(ModuleParameters(params={name: ''}), name) == ''
            assert getattr(ModuleParameters(params={name: 'none'}), name) == ''
            assert getattr(ModuleParameters(params={}), name) is None

    def test_api_parameters_with_the_new_properties(self):
        p = ApiParameters(params=DEVICE)
        assert p.weight == 100
        assert p.description == 'Send US to east'
        assert p.order == 1
        assert p.app_service == '/Common/dns.app/dns'


class TestRecordManager(unittest.TestCase):
    def setUp(self):
        self.spec = ArgumentSpec()
        self.patchers = [
            patch.object(basic, '_ANSIBLE_PROFILE', 'legacy', create=True),
            patch(MODULE + '.tmos_version'),
            patch(MODULE + '.send_teem'),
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
        return mm

    def existing(self, mm, longest_match='no', device=None):
        mm.exists = Mock(return_value=True)
        mm.client.api.get = Mock(side_effect=[
            FakeResponse(200, dict(device or DEVICE)),
            FakeResponse(200, dict(topologyLongestMatch=longest_match)),
        ])
        mm.client.api.patch = Mock(return_value=FakeResponse(200, {}))

    def test_create_sends_the_new_properties(self):
        mm = self.manager(**ARGS)
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(200, {}))

        results = mm.exec_module()

        assert results['changed'] is True
        assert mm.client.api.post.call_args[0][0] == URI
        assert mm.client.api.post.call_args[1]['json'] == dict(
            name=NAME, score=100, description='Send US to east', order=1, appService='/Common/dns.app/dns',
        )
        assert results['description'] == 'Send US to east'
        assert results['order'] == 1
        assert results['app_service'] == '/Common/dns.app/dns'

    def test_create_does_not_send_empty_strings(self):
        mm = self.manager(source=dict(country='US'), destination=dict(datacenter='east-dc'), description='none', app_service='')
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock(return_value=FakeResponse(200, {}))

        mm.exec_module()

        assert mm.client.api.post.call_args[1]['json'] == dict(name=NAME)

    def test_create_check_mode_does_not_write(self):
        mm = self.manager(_ansible_check_mode=True, **ARGS)
        mm.exists = Mock(return_value=False)
        mm.client.api.post = Mock()

        assert mm.exec_module()['changed'] is True
        mm.client.api.post.assert_not_called()

    def test_idempotent_when_the_device_matches(self):
        mm = self.manager(**ARGS)
        self.existing(mm)

        assert mm.exec_module()['changed'] is False
        mm.client.api.patch.assert_not_called()

    def test_idempotent_when_clearing_properties_that_are_not_set(self):
        mm = self.manager(
            source=dict(country='US'), destination=dict(datacenter='east-dc'), description='none', app_service='none'
        )
        self.existing(mm, device=dict(name=NAME, order=1, score=100))

        assert mm.exec_module()['changed'] is False

    def test_update_changes_description_weight_and_app_service(self):
        mm = self.manager(
            source=dict(country='US'), destination=dict(datacenter='east-dc'),
            weight=5, description='none', app_service='none',
        )
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.patch.call_args[0][0] == ITEM_URI
        assert mm.client.api.patch.call_args[1]['json'] == dict(score=5, description='', appService='')
        assert mm.client.api.get.call_count == 1

    def test_update_order_when_longest_match_is_disabled(self):
        mm = self.manager(source=dict(country='US'), destination=dict(datacenter='east-dc'), order=2)
        self.existing(mm, longest_match='no')

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.get.call_args[0][0] == SETTINGS_URI
        assert mm.client.api.patch.call_args[1]['json'] == dict(order=2)

    def test_update_order_fails_when_longest_match_is_enabled(self):
        mm = self.manager(source=dict(country='US'), destination=dict(datacenter='east-dc'), order=2)
        self.existing(mm, longest_match='yes')

        with pytest.raises(F5ModuleError, match='topology-longest-match is enabled'):
            mm.exec_module()
        mm.client.api.patch.assert_not_called()

    def test_update_order_check_mode_also_fails_when_longest_match_is_enabled(self):
        mm = self.manager(_ansible_check_mode=True, source=dict(country='US'), destination=dict(datacenter='east-dc'), order=2)
        self.existing(mm, longest_match='yes')

        with pytest.raises(F5ModuleError, match='topology-longest-match is enabled'):
            mm.exec_module()

    def test_update_check_mode_does_not_write(self):
        mm = self.manager(_ansible_check_mode=True, source=dict(country='US'), destination=dict(datacenter='east-dc'), weight=5)
        self.existing(mm)

        assert mm.exec_module()['changed'] is True
        mm.client.api.patch.assert_not_called()

    def test_reading_the_settings_can_fail(self):
        mm = self.manager(source=dict(country='US'), destination=dict(datacenter='east-dc'), order=2)
        mm.client.api.get = Mock(return_value=FakeResponse(500, 'boom'))
        with pytest.raises(F5ModuleError, match='boom'):
            mm.verify_order_can_change()

        mm.client.api.get = Mock(return_value=FakeResponse(200, raises=True))
        with pytest.raises(F5ModuleError, match='no json'):
            mm.verify_order_can_change()

    def test_remove(self):
        mm = self.manager(source=dict(country='US'), destination=dict(datacenter='east-dc'), state='absent')
        mm.exists = Mock(side_effect=[True, False])
        mm.client.api.delete = Mock(return_value=FakeResponse(200, {}))

        assert mm.exec_module()['changed'] is True
        assert mm.client.api.delete.call_args[0][0] == ITEM_URI

    def test_remove_when_absent_does_nothing(self):
        mm = self.manager(source=dict(country='US'), destination=dict(datacenter='east-dc'), state='absent')
        mm.exists = Mock(return_value=False)

        assert mm.exec_module()['changed'] is False

    def test_remove_check_mode(self):
        mm = self.manager(_ansible_check_mode=True, source=dict(country='US'), destination=dict(datacenter='east-dc'), state='absent')
        mm.exists = Mock(return_value=True)
        mm.client.api.delete = Mock()

        assert mm.exec_module()['changed'] is True
        mm.client.api.delete.assert_not_called()

    def test_remove_fails_when_the_record_remains(self):
        mm = self.manager(source=dict(country='US'), destination=dict(datacenter='east-dc'), state='absent')
        mm.exists = Mock(return_value=True)
        mm.client.api.delete = Mock(return_value=FakeResponse(200, {}))

        with pytest.raises(F5ModuleError, match='Failed to delete'):
            mm.exec_module()

    def test_remove_from_device_error(self):
        mm = self.manager(source=dict(country='US'), destination=dict(datacenter='east-dc'), state='absent')
        mm.client.api.delete = Mock(return_value=FakeResponse(500, 'cannot delete'))

        with pytest.raises(F5ModuleError, match='cannot delete'):
            mm.remove_from_device()

    def test_exists(self):
        mm = self.manager(source=dict(country='US'), destination=dict(datacenter='east-dc'))
        mm.client.api.get = Mock(return_value=FakeResponse(404, dict(code=404)))
        assert mm.exists() is False
        mm.client.api.get = Mock(return_value=FakeResponse(200, {}))
        assert mm.exists() is True
        mm.client.api.get = Mock(return_value=FakeResponse(302, {}))
        assert mm.exists() is None
        mm.client.api.get = Mock(return_value=FakeResponse(500, dict(message='server down')))
        with pytest.raises(F5ModuleError, match='server down'):
            mm.exists()
        mm.client.api.get = Mock(return_value=FakeResponse(503, dict(code=503)))
        with pytest.raises(F5ModuleError):
            mm.exists()
        mm.client.api.get = Mock(return_value=FakeResponse(200, raises=True))
        with pytest.raises(F5ModuleError, match='no json'):
            mm.exists()

    def test_create_on_device_errors(self):
        mm = self.manager(**ARGS)
        mm.changes = mm.changes.__class__(params=dict(weight=100))
        mm.client.api.post = Mock(return_value=FakeResponse(400, dict(message='bad')))
        with pytest.raises(F5ModuleError):
            mm.create_on_device()
        mm.client.api.post = Mock(return_value=FakeResponse(200, raises=True))
        with pytest.raises(F5ModuleError, match='no json'):
            mm.create_on_device()

    def test_update_on_device_errors(self):
        mm = self.manager(**ARGS)
        mm.client.api.patch = Mock(return_value=FakeResponse(400, dict(message='bad')))
        with pytest.raises(F5ModuleError):
            mm.update_on_device()
        mm.client.api.patch = Mock(return_value=FakeResponse(200, raises=True))
        with pytest.raises(F5ModuleError, match='no json'):
            mm.update_on_device()

    def test_read_current_from_device_errors(self):
        mm = self.manager(**ARGS)
        mm.client.api.get = Mock(return_value=FakeResponse(400, dict(message='bad')))
        with pytest.raises(F5ModuleError):
            mm.read_current_from_device()
        mm.client.api.get = Mock(return_value=FakeResponse(200, raises=True))
        with pytest.raises(F5ModuleError, match='no json'):
            mm.read_current_from_device()

    def test_deprecation_warnings_are_announced(self):
        mm = self.manager(**ARGS)
        mm.client.module = Mock()
        mm._announce_deprecations({'__warnings': [dict(msg='old', version='9.9')]})
        mm.client.module.deprecate.assert_called_once_with(msg='old', version='9.9')

    def test_difference_without_a_device_value(self):
        assert Difference(ModuleParameters(params=dict(weight=5))).compare('weight') == 5

    def test_a_dictionary_change_is_merged(self):
        mm = self.manager(**ARGS)
        with patch.object(Difference, 'compare', return_value=dict(score=1)):
            assert mm.should_update() is True
        assert mm.changes.weight == 1

    def test_returning_changes_propagates_errors(self):
        class Broken(ReportableChanges):
            @property
            def weight(self):
                raise ValueError('broken')

        with pytest.raises(ValueError, match='broken'):
            Broken(params=dict(weight=1)).to_return()

    def test_main_exits_with_results(self):
        set_module_args(dict(provider=PROVIDER, source=dict(country='US'), destination=dict(datacenter='east-dc')))
        with patch.object(ModuleManager, 'exec_module', return_value={'changed': False}):
            with pytest.raises(SystemExit):
                main()

    def test_main_fails_on_module_error(self):
        set_module_args(dict(provider=PROVIDER, source=dict(country='US'), destination=dict(datacenter='east-dc')))
        with patch.object(ModuleManager, 'exec_module', side_effect=F5ModuleError('device said no')):
            with patch.object(AnsibleModule, 'fail_json', side_effect=SystemExit(1)) as fail_json:
                with pytest.raises(SystemExit):
                    main()
        fail_json.assert_called_once_with(msg='device said no')

    @pytest.mark.filterwarnings('ignore::RuntimeWarning')
    def test_module_runs_as_a_script(self):
        set_module_args(dict(
            provider=PROVIDER, source=dict(country='US'), destination=dict(datacenter='east-dc'), state='absent'
        ))
        client = MagicMock()
        client.api.get.return_value = FakeResponse(404, dict(code=404))
        with patch(UTILS + '.bigip.F5RestClient', return_value=client):
            with patch(UTILS + '.icontrol.tmos_version'), patch(UTILS + '.teem.send_teem'):
                with pytest.raises(SystemExit):
                    runpy.run_module(MODULE, run_name='__main__')
